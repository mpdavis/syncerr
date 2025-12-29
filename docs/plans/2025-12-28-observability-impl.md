# Prometheus Metrics Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add Prometheus metrics endpoint to syncerr for alerting and Grafana dashboards.

**Architecture:** Add prometheus_client library, define 4 metrics at module level, instrument execute_rsync() to update metrics, expose /syncerr/metrics endpoint.

**Tech Stack:** prometheus_client Python library, Flask

**Design doc:** `docs/plans/2025-12-28-observability-design.md`

---

### Task 1: Add prometheus_client dependency

**Files:**
- Modify: `requirements.txt`

**Step 1: Add the dependency**

Add `prometheus_client` to requirements.txt:

```
Flask>=2.0.0
prometheus_client>=0.17.0
```

**Step 2: Install the dependency**

Run: `source venv/bin/activate && pip install -r requirements.txt`
Expected: Successfully installed prometheus_client

**Step 3: Commit**

```bash
git add requirements.txt
git commit -m "deps: add prometheus_client for metrics"
```

---

### Task 2: Define Prometheus metrics

**Files:**
- Modify: `webhook.py:1-40` (imports and module-level definitions)

**Step 1: Add imports**

After line 15 (`from flask import Flask, request, jsonify, Blueprint`), add:

```python
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
```

**Step 2: Define metrics**

After line 23 (`api = Blueprint('syncerr', __name__, url_prefix='/syncerr')`), add:

```python
# Prometheus metrics
SYNCS_TOTAL = Counter(
    'syncerr_syncs_total',
    'Total number of sync operations',
    ['status']
)
SYNC_DURATION = Histogram(
    'syncerr_sync_duration_seconds',
    'Duration of sync operations in seconds',
    buckets=[30, 60, 120, 300, 600, 1800, 3600, 7200]
)
SYNC_BYTES = Counter(
    'syncerr_sync_bytes_transferred_total',
    'Total bytes transferred across all syncs'
)
SYNC_IN_PROGRESS = Gauge(
    'syncerr_sync_in_progress',
    'Whether a sync is currently in progress (1=yes, 0=no)'
)
```

**Step 3: Verify syntax**

Run: `python -m py_compile webhook.py`
Expected: No output (success)

**Step 4: Commit**

```bash
git add webhook.py
git commit -m "feat: define Prometheus metrics"
```

---

### Task 3: Add /metrics endpoint

**Files:**
- Modify: `webhook.py` (add route after health endpoint, around line 230)

**Step 1: Add metrics route**

After the `health()` function (after line 231 `return jsonify({'status': 'healthy'}), 200`), add:

```python


@api.route('/metrics', methods=['GET'])
def metrics():
    """Prometheus metrics endpoint."""
    return generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}
```

**Step 2: Verify endpoint works**

Run: `python webhook.py &` (start in background)
Run: `curl http://localhost:5000/syncerr/metrics`
Expected: Prometheus metrics output including `syncerr_syncs_total`, `syncerr_sync_duration_seconds`, etc.
Run: `pkill -f "python webhook.py"` (stop server)

**Step 3: Commit**

```bash
git add webhook.py
git commit -m "feat: add /metrics endpoint"
```

---

### Task 4: Instrument execute_rsync with metrics

**Files:**
- Modify: `webhook.py:92-163` (execute_rsync function)

**Step 1: Import time module**

At top of file with other imports (around line 11), add:

```python
import time
```

**Step 2: Add timing and in_progress gauge**

In `execute_rsync()`, after line 98 (`task.status = 'running'`), add:

```python
    SYNC_IN_PROGRESS.set(1)
    start_time = time.time()
```

**Step 3: Update metrics on success**

In `execute_rsync()`, after line 141 (`logger.info(f"Task {task.task_id} completed successfully")`), add:

```python
        duration = time.time() - start_time
        SYNCS_TOTAL.labels(status='success').inc()
        SYNC_DURATION.observe(duration)
        # Parse transferred bytes from progress (remove commas)
        try:
            bytes_transferred = int(task.progress['transferred'].replace(',', ''))
            SYNC_BYTES.inc(bytes_transferred)
        except (ValueError, AttributeError):
            pass  # Skip if bytes can't be parsed
```

**Step 4: Update metrics on failure**

In `execute_rsync()`, after line 153 (`logger.error(f"Task {task.task_id} failed: {e}")`), add:

```python
        SYNCS_TOTAL.labels(status='failed').inc()
        SYNC_DURATION.observe(time.time() - start_time)
```

**Step 5: Clear in_progress gauge in finally block**

In `execute_rsync()`, in the finally block after line 162 (`current_task = None`), add:

```python
        SYNC_IN_PROGRESS.set(0)
```

**Step 6: Verify syntax**

Run: `python -m py_compile webhook.py`
Expected: No output (success)

**Step 7: Commit**

```bash
git add webhook.py
git commit -m "feat: instrument execute_rsync with Prometheus metrics"
```

---

### Task 5: Manual verification

**Step 1: Start the service**

Run: `source venv/bin/activate && python webhook.py`

**Step 2: Check metrics endpoint**

Run (in another terminal): `curl -s http://localhost:5000/syncerr/metrics | grep syncerr`

Expected output includes:
```
# HELP syncerr_syncs_total Total number of sync operations
# TYPE syncerr_syncs_total counter
# HELP syncerr_sync_duration_seconds Duration of sync operations in seconds
# TYPE syncerr_sync_duration_seconds histogram
# HELP syncerr_sync_bytes_transferred_total Total bytes transferred across all syncs
# TYPE syncerr_sync_bytes_transferred_total counter
# HELP syncerr_sync_in_progress Whether a sync is currently in progress (1=yes, 0=no)
# TYPE syncerr_sync_in_progress gauge
syncerr_sync_in_progress 0.0
```

**Step 3: Trigger a sync and verify metrics update**

Run: `curl -X POST http://localhost:5000/syncerr/webhook`
Wait a few seconds for sync to complete (or fail if rsync not configured)
Run: `curl -s http://localhost:5000/syncerr/metrics | grep syncerr_syncs_total`

Expected: Counter should show at least one sync (success or failed)

**Step 4: Stop service**

Press Ctrl+C in the terminal running webhook.py

---

### Task 6: Update CLAUDE.md

**Files:**
- Modify: `CLAUDE.md`

**Step 1: Add metrics endpoint to documentation**

In the Architecture section, update the diagram to include the metrics endpoint. Add a note about observability.

**Step 2: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: add metrics endpoint to CLAUDE.md"
```
