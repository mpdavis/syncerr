# Testing Patterns

**Analysis Date:** 2026-02-05

## Test Framework

**Status:** No automated testing framework detected

**Current State:**
- No test files found (no `*_test.py`, `test_*.py`, or `*_spec.py` files)
- No test runner configured (no `pytest.ini`, `tox.ini`, or `setup.cfg`)
- No test framework imported in dependencies (no pytest, unittest, nose2)
- Manual testing via curl commands documented in `CLAUDE.md`

**Manual Test Commands:**
```bash
curl http://localhost:5000/syncerr/health
curl -X POST http://localhost:5000/syncerr/webhook
curl http://localhost:5000/syncerr/status
curl http://localhost:5000/syncerr/metrics
```

## Test File Organization

**Recommended Location:**
When tests are added, follow this structure:
- Co-located tests: `test_webhook.py` adjacent to `webhook.py`
- Test directory option: `tests/` directory at project root with structure matching `src/`
- Naming convention: `test_*.py` or `*_test.py` (pytest standard)

## Testing Gaps

**What's Not Tested:**
- HTTP route handlers (`webhook()`, `status()`, `health()`, `metrics()`)
- Task queueing logic
- Rsync execution and subprocess handling
- Progress parsing (`parse_rsync_progress()`)
- Configuration loading (`load_config()`)
- Discord notification functions
- Stat parsing (`parse_rsync_stats()`)
- Error handling paths (subprocess failures, permission errors)
- Thread safety of task state
- Concurrent webhook requests

**Risk Assessment:**

**High Priority:**
- `execute_rsync()` (`webhook.py`, lines 115-217): Core rsync execution, subprocess management, progress parsing, error handling. Currently untested subprocess interactions could mask silent failures.
- `load_config()` (`config.py`, lines 17-52): Configuration validation. Missing config or malformed TOML could crash startup. No validation tests.
- Task state mutations under concurrent access: `webhook()` increments `task_counter`, calls `task.to_dict()` - no thread safety verification tests.

**Medium Priority:**
- `parse_rsync_progress()` (`webhook.py`, lines 92-112): Regex parsing of rsync output. Brittle regex patterns (lines 102) not validated against actual rsync variations.
- `parse_rsync_stats()` (`notifications.py`, lines 23-48): Stat extraction via regex. Not verified against real rsync output formats.
- Discord notification functions (`send_transfer_start()`, `send_transfer_complete()` in `notifications.py`): Graceful degradation documented but not verified.

**Low Priority:**
- Route handlers are thin wrappers and would benefit from Flask testing client tests
- `format_bytes()` utility function for human-readable output

## Code Structure for Testing

**Observable Entry Points:**
1. HTTP routes (Flask testing client):
   - `POST /syncerr/webhook` - queues task
   - `GET /syncerr/status` - returns task status
   - `GET /syncerr/health` - health check
   - `GET /syncerr/metrics` - Prometheus metrics

2. Direct function calls (unit testing):
   - `execute_rsync(task)` - main rsync execution
   - `parse_rsync_progress(line, task)` - progress parsing
   - `load_config(config_path)` - config loading
   - `parse_rsync_stats(output)` - stat extraction
   - `send_transfer_start()`, `send_transfer_complete(stats, success)` - notifications

3. Integration points:
   - Task queue (`task_queue.Queue()`)
   - Worker thread (`worker()`)
   - Subprocess execution (`subprocess.Popen`)
   - Prometheus metrics updates

## Recommended Testing Approach

**For Unit Tests (pytest):**
```python
# test_webhook.py - Flask route testing

import pytest
from webhook import app, RsyncTask, parse_rsync_progress, task_queue
from flask import json

@pytest.fixture
def client():
    """Flask test client"""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_health_endpoint(client):
    """Test health check endpoint"""
    response = client.get('/syncerr/health')
    assert response.status_code == 200
    assert response.json['status'] == 'healthy'

def test_webhook_returns_202(client):
    """Test webhook returns 202 Accepted"""
    response = client.post('/syncerr/webhook')
    assert response.status_code == 202
    assert response.json['success'] is True
    assert 'task' in response.json
```

**For Configuration Tests:**
```python
# test_config.py

import pytest
from pathlib import Path
from config import load_config

def test_load_config_missing_file():
    """Test FileNotFoundError on missing config"""
    with pytest.raises(FileNotFoundError):
        load_config('/nonexistent/path/syncerr.toml')

def test_load_config_missing_section():
    """Test ValueError on missing required section"""
    # Create temp TOML with missing [rsync] section
    config_text = "[syncerr]\nhost = '0.0.0.0'\n"
    with pytest.raises(ValueError, match="Missing required section"):
        # load from temp file
        pass
```

**For Rsync Progress Parsing:**
```python
# test_progress.py

from webhook import parse_rsync_progress, RsyncTask

def test_parse_rsync_progress_basic():
    """Test parsing standard progress line"""
    task = RsyncTask(1)
    line = "  1,234,567  12%  123.45kB/s    0:00:12"

    parse_rsync_progress(line, task)

    assert task.progress['percentage'] == 12
    assert task.progress['transferred'] == '1,234,567'
    assert task.progress['rate'] == '123.45kB/s'

def test_parse_rsync_progress_large_files():
    """Test parsing with larger file sizes"""
    task = RsyncTask(1)
    line = "  5,234,567,890  85%  45.67MB/s    0:01:32"

    parse_rsync_progress(line, task)

    assert task.progress['percentage'] == 85
    assert '5,234,567,890' in task.progress['transferred']
    assert 'MB/s' in task.progress['rate']
```

## Fixtures and Factories

**Recommended Fixtures:**
```python
# conftest.py or test_fixtures.py

import pytest
from webhook import RsyncTask

@pytest.fixture
def sample_task():
    """Create a sample rsync task"""
    return RsyncTask(task_id=1)

@pytest.fixture
def rsync_stats_output():
    """Sample rsync --stats output"""
    return """sending incremental file list
files,0,0
.
config/
config/settings.json
       123,456 100%   10.23MB/s    0:00:00 (xfr#1, to-chk=0/2)
Number of files: 2
Number of regular files transferred: 1
Total file size: 123,456 bytes
Total transferred file size: 123,456 bytes
Literal data: 123,456 bytes
Matched data: 0 bytes
File list size: 0 bytes
File list generation time: 0.001 seconds
File list transfer time: 0.000 seconds
Total bytes sent: 123,789
Total bytes received: 456
sent 123,789 bytes  received 456 bytes  248,490 bytes/sec
total size is 123,456  speedup is 1.00
"""

@pytest.fixture
def temp_config_file(tmp_path):
    """Create a temporary config file for testing"""
    config_path = tmp_path / "test_syncerr.toml"
    config_path.write_text("""
[syncerr]
host = "0.0.0.0"
port = 5000

[rsync]
command = ["rsync", "-av", "source/", "dest/"]
""")
    return str(config_path)
```

## Mocking Recommendations

**What to Mock:**
- `subprocess.Popen`: Mock rsync execution to avoid actual file operations
- `discord_webhook.DiscordWebhook`: Mock Discord API calls to prevent external requests
- `logging.FileHandler`: Mock file writes in unit tests
- Environment variables: Mock `DISCORD_WEBHOOK_URL` checks

**What NOT to Mock:**
- `threading.Lock()` - essential for testing thread safety
- `queue.Queue()` - core to task queuing logic
- Configuration loading - should test actual TOML parsing
- Task state transitions - essential for testing correctness

**Example Mock Setup:**
```python
import pytest
from unittest.mock import Mock, patch, MagicMock

@pytest.fixture
def mock_subprocess():
    """Mock subprocess.Popen for rsync execution"""
    with patch('subprocess.Popen') as mock_popen:
        # Setup mock process
        mock_process = MagicMock()
        mock_process.stdout = iter([
            "sending incremental file list\n",
            "    1,234,567  50%  100.00kB/s    0:00:10\n",
            "    1,234,567  100%  100.00kB/s    0:00:12 (xfr#1, to-chk=0/1)\n"
        ])
        mock_process.wait.return_value = 0
        mock_popen.return_value = mock_process
        yield mock_popen

@pytest.fixture
def mock_discord():
    """Mock Discord webhook calls"""
    with patch('notifications.DiscordWebhook'):
        yield
```

## Coverage Targets

**Recommended Requirements:**
- Statements: 80%+ coverage
- Branches: 75%+ coverage (conditional error paths)
- Critical functions: 100% coverage
  - `execute_rsync()` - core functionality
  - `load_config()` - startup validation
  - `parse_rsync_progress()- data extraction
  - `parse_rsync_stats()` - stat parsing

**View Coverage:**
```bash
# Install pytest-cov
pip install pytest-cov

# Run tests with coverage report
pytest --cov=. --cov-report=html

# View HTML report
open htmlcov/index.html
```

## Test Types

**Unit Tests:**
- Scope: Individual functions in isolation
- Approach: Mock external dependencies (subprocess, Discord, filesystem)
- Files: `test_config.py`, `test_notifications.py`
- Examples: `test_format_bytes()`, `test_parse_rsync_stats()`, `test_load_config()`

**Integration Tests:**
- Scope: Multiple components together (e.g., webhook → queue → worker)
- Approach: Use Flask test client, mock only subprocess/Discord
- Files: `test_integration.py`
- Examples: Webhook request → task queuing → worker processing

**End-to-End Tests (Manual):**
- Scope: Full system with actual rsync
- Approach: Docker or dedicated test environment
- Current method: curl commands in `CLAUDE.md`
- Recommended addition: systemd integration tests via systemctl

## Test Patterns to Adopt

**Async/Background Thread Testing:**
Since `execute_rsync()` runs in a daemon worker thread, tests need to handle thread safety:
```python
import time
from queue import Queue
from threading import Lock

def test_task_state_updates_thread_safe():
    """Verify task state updates are thread-safe"""
    task = RsyncTask(1)
    task_lock = Lock()

    # Simulate concurrent access to task state
    def update_task():
        with task_lock:
            task.status = 'running'
            task.progress['percentage'] = 50

    # Run in thread
    thread = Thread(target=update_task)
    thread.start()
    thread.join()

    assert task.status == 'running'
    assert task.progress['percentage'] == 50
```

**Error Simulation:**
```python
def test_rsync_failure_handling(mock_subprocess):
    """Test handling of rsync failure"""
    # Setup mock to fail
    mock_subprocess.return_value.wait.return_value = 23  # rsync error code

    task = RsyncTask(1)
    execute_rsync(task)

    assert task.status == 'failed'
    assert task.error is not None
    assert 'CalledProcessError' in str(task.error)
```

---

*Testing analysis: 2026-02-05*
