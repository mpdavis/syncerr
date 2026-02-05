# Coding Conventions

**Analysis Date:** 2026-02-05

## Naming Patterns

**Files:**
- Lowercase with underscores: `webhook.py`, `config.py`, `notifications.py`
- Module names reflect their primary responsibility (e.g., `webhook.py` for Flask routes, `config.py` for configuration loading)

**Functions:**
- snake_case: `parse_rsync_progress()`, `execute_rsync()`, `send_transfer_start()`, `load_config()`
- Descriptive verb-noun pattern: `format_bytes()`, `parse_rsync_stats()`
- Route handlers follow Flask convention: simple verb names like `webhook()`, `status()`, `health()`, `metrics()`

**Variables:**
- snake_case for local variables and module-level state: `task_queue`, `current_task`, `task_lock`, `task_counter`
- UPPERCASE_SNAKE_CASE for module-level constants: `RSYNC_COMMAND`, `HOST`, `PORT`, `LOG_FILE`, `LOG_LEVEL`, `COLORS`
- Descriptive names reflecting purpose: `stdout_lines`, `stderr_lines`, `returncode`, `bytes_transferred`

**Types/Classes:**
- PascalCase: `RsyncTask`
- Single responsibility: `RsyncTask` represents a single rsync operation

## Code Style

**Formatting:**
- 4-space indentation (Python default)
- No explicit formatter configured (no .pylintrc, .prettierrc, or pyproject.toml detected)
- Line length appears to follow Python convention (readable length, typically ~100 chars)
- Blank lines between functions and logical sections

**Linting:**
- No automated linting tools configured (no .pylintrc, flake8, or similar)
- Code follows PEP 8 conventions informally
- Type hints used selectively: `load_config(config_path: str = "syncerr.toml") -> dict`, `format_bytes(num_bytes: int) -> str`, `send_transfer_complete(stats: dict, success: bool) -> None`

## Import Organization

**Order:**
1. Standard library imports: `logging`, `subprocess`, `threading`, `time`, `datetime`, `queue`, `pathlib`, `sys`, `os`, `re`
2. Third-party imports: `Flask`, `prometheus_client`, `discord_webhook`
3. Local imports: `config`, `notifications`

**Path Aliases:**
- Relative imports used for local modules: `from config import ...`, `from notifications import ...`
- No alias system detected (no barrel files or path remapping)

**Example from `webhook.py`:**
```python
import logging
import subprocess
import threading
import time
from datetime import datetime
from queue import Queue

from flask import Flask, request, jsonify, Blueprint
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

from config import RSYNC_COMMAND, HOST, PORT, LOG_FILE, LOG_LEVEL
from notifications import send_transfer_start, send_transfer_complete, parse_rsync_stats
```

## Error Handling

**Patterns:**
- Exception-specific catching: `except subprocess.CalledProcessError as e:`, `except FileNotFoundError:`, `except ValueError:`
- Generic `Exception` catch as fallback for unknown errors in long-running operations
- Graceful degradation for non-critical operations (e.g., Discord notifications are "best-effort", don't break rsync)
- Error logging with context: `logger.error(f"Task {task.task_id} failed: {e}")`

**Example from `webhook.py` (lines 187-212):**
```python
except subprocess.CalledProcessError as e:
    task.status = 'failed'
    rsync_output = e.stdout if hasattr(e, 'stdout') else ''.join(stdout_lines)
    task.error = {
        'message': str(e),
        'stdout': rsync_output,
        'stderr': e.stderr if hasattr(e, 'stderr') else '',
        'returncode': e.returncode
    }
    logger.error(f"Task {task.task_id} failed: {e}")
    SYNCS_TOTAL.labels(status='failed').inc()
    SYNC_DURATION.observe(time.time() - start_time)
```

**Example from `notifications.py` (lines 90-92):**
```python
except Exception as e:
    # Best-effort notification - don't break rsync on notification failure
    logger.warning(f"Failed to send start notification: {e}")
```

## Logging

**Framework:** Python `logging` module (standard library)

**Configuration:** Set up in `webhook.py` (lines 48-57):
```python
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)
```

**Patterns:**
- Each module gets its own logger: `logger = logging.getLogger(__name__)`
- Log level configured via environment (from `config.py`): `LOG_LEVEL` defaults to "INFO"
- Both file and console output by default
- Contextual logging includes task IDs and relevant state: `logger.info(f"Task {task.task_id} progress: {percentage}%")`
- Info level for operations: webhook triggers, task completion, transfer notifications
- Debug level for progress updates: `logger.debug(f"Task {task.task_id} progress: {percentage}% - {transferred} at {rate}")`
- Error level for failures: `logger.error(f"Task {task.task_id} failed: {e}")`
- Warning level for non-critical failures: `logger.warning(f"Failed to send start notification: {e}")`

## Comments

**When to Comment:**
- Docstrings for all functions and classes (module-level and function-level)
- Inline comments for regex patterns and non-obvious logic
- Comments on complex operations like rsync progress parsing

**Docstrings:**
- Used consistently in all public functions
- Format: triple-quoted strings with concise description
- Include purpose and context when helpful

**Examples:**
```python
def parse_rsync_progress(line, task):
    """Parse rsync progress output and update task progress."""
    # Comment explains the rsync format being parsed
    # rsync --info=progress2 format:
    # "  1,234,567  12%  123.45kB/s    0:00:12"
    # or with file info:
    # "  1,234,567  12%  123.45kB/s    0:00:12  (xfr#1, to-chk=99/100)"
```

```python
def send_transfer_complete(stats: dict, success: bool) -> None:
    """
    Send a Discord notification when a transfer completes.

    Colors:
        - Green (#00FF00): Successful transfer with files transferred
        - Gray (#808080): Successful transfer with 0 files (no changes)
        - Crimson (#DC143C): Failed transfer

    Args:
        stats: dict with 'files_transferred' and 'total_size_bytes' keys
        success: True if rsync completed successfully, False otherwise
    """
```

## Function Design

**Size:** Functions are generally 5-40 lines
- Simple route handlers (`health()`, `metrics()`): 1-3 lines
- Data transformation (`format_bytes()`, `parse_rsync_stats()`): 5-10 lines
- Complex operations (`execute_rsync()`): ~85 lines with clear logical sections

**Parameters:**
- Explicit is preferred over implicit
- Type hints on public functions: `load_config(config_path: str = "syncerr.toml") -> dict`
- Task objects passed as parameters for state updates: `parse_rsync_progress(line, task)`, `execute_rsync(task)`

**Return Values:**
- Explicit returns for data: `to_dict()` returns dict representation of task
- Dictionary returns for stats: `parse_rsync_stats()` returns dict with keys
- None returns acceptable for notification functions that log side effects
- HTTP responses via Flask `jsonify()`: `return jsonify({...}), 202`

## Module Design

**Exports:**
- All public functions are top-level and directly importable
- Used by other modules: `config.py` exports module-level constants (`RSYNC_COMMAND`, `HOST`, etc.)
- Functions imported at module level for use: `from config import RSYNC_COMMAND, HOST, PORT, LOG_FILE, LOG_LEVEL`

**Module Responsibilities:**
- `webhook.py`: HTTP routes, task queuing, worker thread, rsync execution
- `config.py`: Configuration file loading, validation, module-level constant exports
- `notifications.py`: Discord integration, stat parsing, formatting helpers

**Examples of module-level exports from `config.py`:**
```python
# Extract configuration values for backward compatibility
RSYNC_COMMAND = _config["rsync"]["command"]
# ... (processing)

# Server configuration with defaults
HOST = _config["syncerr"].get("host", "0.0.0.0")
PORT = _config["syncerr"].get("port", 5000)
LOG_LEVEL = _config["syncerr"].get("log_level", "INFO").upper()
LOG_FILE = _config["syncerr"].get("log_file", "syncerr.log")
```

**Thread Safety:**
- Uses `threading.Lock()` for protecting shared state: `task_lock`, `task_counter_lock`
- Lock context manager pattern: `with task_lock:` to ensure proper release

---

*Convention analysis: 2026-02-05*
