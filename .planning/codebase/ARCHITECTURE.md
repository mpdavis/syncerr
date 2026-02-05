# Architecture

**Analysis Date:** 2026-02-05

## Pattern Overview

**Overall:** Single-threaded producer-consumer queue with asynchronous task execution

**Key Characteristics:**
- Flask HTTP API layer with `/syncerr/*` Blueprint prefix for reverse proxy routing
- Webhook endpoint (POST) enqueues rsync tasks immediately with HTTP 202 Accepted response
- Background worker thread processes tasks sequentially from a thread-safe Queue
- Real-time progress parsing via regex pattern matching on rsync stdout
- Prometheus metrics collection for monitoring and observability
- Discord webhook integration for transfer event notifications
- Thread-safe task state management using `threading.Lock`

## Layers

**HTTP API Layer:**
- Purpose: Accept webhook requests from *arr stack applications and provide status/health/metrics endpoints
- Location: `webhook.py` (lines 22-295)
- Contains: Flask app initialization, Blueprint route definitions, request handlers
- Depends on: Flask, prometheus_client, config module
- Used by: External services (Sonarr, Radarr, etc.) via HTTP, monitoring systems via `/metrics`

**Task Queue Layer:**
- Purpose: Decouple webhook receipt from rsync execution to prevent blocking; serialize task execution
- Location: `webhook.py` (lines 59-62, 220-232)
- Contains: `Queue()` instance, worker thread target function
- Depends on: Python `queue.Queue`, `threading`
- Used by: HTTP layer (enqueues tasks), worker thread (consumes tasks)

**Execution Layer:**
- Purpose: Execute rsync subprocess with progress tracking and result capture
- Location: `webhook.py` (lines 115-217, function `execute_rsync()`)
- Contains: subprocess management, real-time output parsing, error handling, metrics recording
- Depends on: subprocess module, notifications module, Prometheus metrics, config module
- Used by: Worker thread

**Configuration Layer:**
- Purpose: Load and validate runtime configuration from TOML file with defaults
- Location: `config.py` (lines 17-73)
- Contains: TOML file loader, configuration validation, module-level constants for backward compatibility
- Depends on: `tomllib` (Python 3.11+), `pathlib`
- Used by: Webhook.py, notifications.py (optionally via environment variables)

**Notifications Layer:**
- Purpose: Send Discord webhook notifications for transfer events and parse rsync statistics
- Location: `notifications.py` (lines 1-157)
- Contains: Discord webhook API client wrapper, rsync output parsing, color-coded embed formatting
- Depends on: discord_webhook library, regex, logging
- Used by: execute_rsync() function for transfer lifecycle events

## Data Flow

**Webhook Trigger Flow:**

1. External service (Sonarr/Radarr) sends POST to `http://host:5000/syncerr/webhook`
2. HTTP handler in `webhook()` (line 245) creates unique task_id
3. `RsyncTask` object instantiated with queued status (line 255)
4. Task placed on `task_queue` (line 256)
5. HTTP 202 Accepted response returned immediately (line 266)
6. Background worker thread pulls task from queue (line 225)
7. `execute_rsync(task)` called with task object
8. subprocess.Popen spawns rsync with `--info=progress2 --stats` (line 139)
9. Task progress updated in real-time via `parse_rsync_progress()` as output is streamed (line 152)
10. On completion/error, task status set to 'completed' or 'failed' (lines 162, 188)
11. Prometheus metrics incremented (lines 172-177, 197-198)
12. Discord notification sent via `send_transfer_complete()` (line 183, 202)
13. Task state available via GET `/syncerr/status` endpoint (lines 269-279)

**State Management:**

- Task state machine: queued → running → (completed|failed)
- Current task held in module-level `current_task` variable, protected by `task_lock` (lines 61-62)
- Task counter incremented atomically with `task_counter_lock` to generate unique IDs (lines 241-242)
- Queue size queryable via `task_queue.qsize()` for monitoring

## Key Abstractions

**RsyncTask:**
- Purpose: Encapsulate a single rsync execution request with state and result metadata
- Location: `webhook.py` (lines 65-89)
- Pattern: Simple data class with status tracking, progress dictionary, error/result storage
- Attributes: task_id (unique identifier), timestamp (creation time), status (state), result (success output), error (failure details), progress (real-time metrics during execution)

**Prometheus Metrics:**
- Purpose: Expose quantitative observability data for monitoring infrastructure
- Location: `webhook.py` (lines 28-46)
- Metrics:
  - `syncerr_syncs_total`: Counter with status label (success/failed)
  - `syncerr_sync_duration_seconds`: Histogram with 8 buckets (30s to 2h)
  - `syncerr_sync_bytes_transferred_total`: Counter for cumulative bytes
  - `syncerr_sync_in_progress`: Gauge (0 or 1) indicating active task

**Discord Notification System:**
- Purpose: Provide real-time async notifications to operations via Discord embeds
- Location: `notifications.py` (lines 60-157)
- Pattern: Best-effort notification (exceptions logged but don't interrupt rsync)
- Features: Color-coded embeds (blue=start, green=success, gray=no-change, crimson=error), file/size fields

## Entry Points

**HTTP Endpoint - Webhook:**
- Location: `webhook.py` (lines 245-266, route `/syncerr/webhook`)
- Triggers: POST request from external *arr application (Sonarr, Radarr, etc.)
- Responsibilities: Parse request, create task, enqueue, return HTTP 202 with task metadata

**HTTP Endpoint - Status:**
- Location: `webhook.py` (lines 269-279, route `/syncerr/status`)
- Triggers: GET request from client/monitoring system
- Responsibilities: Return current task details, queue size, total tasks processed

**HTTP Endpoint - Health:**
- Location: `webhook.py` (lines 282-285, route `/syncerr/health`)
- Triggers: GET request from load balancer/monitoring
- Responsibilities: Return health status JSON

**HTTP Endpoint - Metrics:**
- Location: `webhook.py` (lines 288-291, route `/syncerr/metrics`)
- Triggers: GET request from Prometheus scraper
- Responsibilities: Return OpenMetrics format output of all Prometheus metrics

**Application Entry Point:**
- Location: `webhook.py` (lines 298-307, `if __name__ == '__main__'` block)
- Triggers: Direct execution via `python webhook.py` or systemd service
- Responsibilities: Load config, start Flask development server on configured HOST:PORT, start background worker thread

## Error Handling

**Strategy:** Fail-safe with detailed error capture and best-effort notifications

**Patterns:**

- Subprocess errors (non-zero exit code) caught as `subprocess.CalledProcessError` and logged (lines 187-202)
- Task error object stores returncode, stdout, stderr, and error message for debugging
- Exceptions during execution captured, logged, and task marked failed (lines 204-212)
- Notification failures logged as warnings but don't interrupt rsync execution (lines 91-92, 156-157) - best-effort notification pattern
- Configuration validation fails on startup with clear FileNotFoundError or ValueError messages (lines 34-50 in config.py)
- Worker thread graceful shutdown on KeyboardInterrupt via sentinel None in queue (line 306)

## Cross-Cutting Concerns

**Logging:**
- Setup: Dual handler (file + console) via basicConfig in webhook.py lines 49-56
- Strategy: Structured log entries with task_id context where applicable
- Levels: Configurable via `LOG_LEVEL` from config (defaults to INFO)
- Framework: Python stdlib `logging` module

**Validation:**
- Configuration: Mandatory sections (syncerr, rsync) and fields validated at startup (config.py lines 43-50)
- Rsync command: Split string or array format supported (config.py lines 59-63)
- HTTP requests: Flask automatically validates POST/GET methods at route level
- Task progress parsing: Regex pattern matching with graceful degradation if lines don't match progress format (lines 101-112)

**Authentication:**
- Placeholder: Fields defined in config (security.require_auth, security.authorized_keys) but not yet implemented in routes
- Current state: No authentication enforcement on endpoints (always accessible)
- Integration point: Would be applied as Flask decorator on protected routes

---

*Architecture analysis: 2026-02-05*
