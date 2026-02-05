# Codebase Concerns

**Analysis Date:** 2026-02-05

## Tech Debt

**Authentication configuration loaded but not enforced:**
- Issue: `REQUIRE_AUTH` and `AUTHORIZED_KEYS` are loaded from `config.py` (lines 72-73) but never used in route handlers
- Files: `config.py:72-73`, `webhook.py:245-280` (all webhook endpoints)
- Impact: Security setting is defined but ignored; all endpoints are publicly accessible regardless of config
- Fix approach: Implement Flask route decorator that checks `REQUIRE_AUTH` and validates request headers/query params against `AUTHORIZED_KEYS` before executing webhook or status endpoints

**Rsync timeout configured but not implemented:**
- Issue: `syncerr.toml.example` defines optional `timeout` field (line 26) but timeout is never applied to subprocess
- Files: `syncerr.toml.example:26`, `webhook.py:139-159`, `config.py` (no timeout extraction)
- Impact: Long-running or hanging rsync processes will block the worker thread indefinitely, preventing any subsequent tasks from executing
- Fix approach: Extract timeout from config in `config.py`, pass to `subprocess.Popen()` via `timeout` parameter with `subprocess.TimeoutExpired` exception handling

**Large output buffering in memory:**
- Issue: All rsync output is accumulated in `stdout_lines` list (lines 134-149 in webhook.py) without size limits
- Files: `webhook.py:134-149, 164-189`
- Impact: Large rsync operations (TB+ transfers with verbose output) could consume unbounded memory, causing OOM kills
- Fix approach: Implement streaming output to disk instead of buffering; keep only last N lines in memory for metrics/logging, or write full output to temporary file on disk

**Bare exception catching in worker loop:**
- Issue: No exception handling in `worker()` function (line 220-233); uncaught exceptions would crash worker thread silently
- Files: `webhook.py:220-233`
- Impact: If any exception occurs outside the try/except in `execute_rsync()`, the worker thread dies and no further tasks process
- Fix approach: Wrap `execute_rsync(task)` call in try/except to catch and log unexpected errors, then continue loop

## Security Considerations

**No input validation on webhook requests:**
- Risk: POST /syncerr/webhook endpoint accepts any request with no validation; can be abused for denial-of-service via queue flooding
- Files: `webhook.py:245-266`
- Current mitigation: Sequential task processing limits throughput, but queue can still grow unbounded
- Recommendations: (1) Implement request rate limiting per IP, (2) Add optional authentication, (3) Limit queue size with rejection policy

**Subprocess command is fixed at startup:**
- Risk: RSYNC_COMMAND is defined in config and not parameterizable per webhook request (good), but operator error in config could enable arbitrary command execution
- Files: `config.py:59-63`, `webhook.py:139`
- Current mitigation: No shell=True used, command is passed as list to Popen
- Recommendations: Validate RSYNC_COMMAND syntax at startup; warn if command contains potentially dangerous flags (e.g., --ignore-errors with delete)

**Environment variable for Discord webhook exposed:**
- Risk: `DISCORD_WEBHOOK_URL` contains secret token; if logs are accessed or process dumped, token is exposed
- Files: `notifications.py:66, 108`
- Current mitigation: Only referenced in notifications module, not logged
- Recommendations: Document that this env var should not be included in systemd unit StandardOutput/StandardError logs; consider using systemd EnvironmentFile with restricted permissions

**No rate limiting on status/metrics endpoints:**
- Risk: Status and metrics endpoints exposed without authentication; can be used for reconnaissance or DoS
- Files: `webhook.py:269-291`
- Current mitigation: Read-only operations only
- Recommendations: Protect status/metrics with same auth mechanism as webhook once implemented

## Performance Bottlenecks

**Single-threaded worker processing:**
- Problem: Queue is processed sequentially by one daemon thread; if rsync takes 1 hour, all queued tasks wait 1 hour
- Files: `webhook.py:220-233, 237-238`
- Cause: Deliberate design decision to prevent concurrent rsync execution (valid for file sync safety), but causes queue backup
- Improvement path: (1) Document expected throughput, (2) Consider multiple workers per source/destination pair if available, (3) Implement priority queue for urgent tasks, (4) Add metrics for queue depth/wait time

**Unbounded task counter without cleanup:**
- Problem: `task_counter` increments indefinitely (line 241); no mechanism to retrieve historical tasks
- Files: `webhook.py:240-252, 278`
- Cause: Tasks stored only in queue and current_task variable; completed tasks are discarded
- Improvement path: (1) Store completed/failed tasks in file or database for audit trail, (2) Implement task retention policy (e.g., keep last 100 tasks), (3) Add task cleanup on startup

**Memory growth from accumulated stdout in rsync output:**
- Problem: See "Large output buffering in memory" in Tech Debt section
- Files: `webhook.py:134-149`
- Cause: Storing every line for post-hoc analysis and Discord notifications
- Improvement path: Stream to disk immediately; parse statistics from live output instead of full buffer

## Fragile Areas

**Progress parsing is regex-based and fragile:**
- Files: `webhook.py:92-112`
- Why fragile: Regex pattern expects specific rsync output format; different rsync versions, flags, or terminal widths could break parsing without visible error
- Safe modification: (1) Test with actual rsync binary, (2) Add unit tests with various rsync output samples, (3) Add debug logging of unparsed lines, (4) Gracefully handle parse failures (silently skip, don't error)
- Test coverage: No test suite exists

**Discord notification retry logic in external library:**
- Files: `notifications.py:74-88, 128-152`
- Why fragile: Uses `discord_webhook` library's `rate_limit_retry=True`; behavior depends on library version
- Safe modification: Test with Discord API rate limits; add timeout to webhook.execute() calls; wrap in dedicated timeout handling
- Test coverage: No tests for Discord failures or timeouts

**Config loading fails at module import time:**
- Files: `config.py:56` (module-level `_config = load_config()`)
- Why fragile: If syncerr.toml is missing or invalid, the entire module fails to import, making it impossible to run tests or other utilities
- Safe modification: (1) Add --init flag to create config from template, (2) Move load_config() call to main() instead of module level, (3) Validate config in separate startup step
- Test coverage: No tests for config loading

**Shutdown behavior undefined for in-flight tasks:**
- Files: `webhook.py:302-307`
- Why fragile: KeyboardInterrupt sends shutdown signal but worker thread joins with 5 second timeout; tasks mid-flight are abandoned without cleanup
- Safe modification: Implement graceful shutdown that waits for current task, drains queue, or saves task state to resume on restart
- Test coverage: No tests for shutdown scenarios

## Test Coverage Gaps

**No test suite:**
- What's not tested: All functionality
- Files: No test files exist in repository
- Risk: Regressions not caught; auth implementation when added will lack tests; config changes could break in production
- Priority: High (add pytest framework with basic unit tests for critical paths: config loading, progress parsing, task queuing)

**No integration tests:**
- What's not tested: End-to-end webhook → rsync flow; Discord notification integration; queue processing under load
- Files: `webhook.py`, `notifications.py`
- Risk: Changes to Flask routing or async behavior could break without warning
- Priority: High (add pytest with mock rsync subprocess and mock Discord webhooks)

**Progress parsing never validated:**
- What's not tested: Regex pattern against actual rsync output; edge cases (0% progress, >100%, unicode filenames)
- Files: `webhook.py:92-112`
- Risk: Silent parsing failures; progress metrics could be incorrect
- Priority: Medium (add test cases with sample rsync output)

## Known Bugs

**Unused stderr_lines variable:**
- Symptoms: stderr_lines is initialized (line 135) but never populated; rsync stderr is merged into stdout (line 142)
- Files: `webhook.py:135, 142`
- Trigger: Every rsync execution
- Workaround: None; this is harmless but indicates incomplete error handling refactoring

## Scaling Limits

**Task queue unbounded size:**
- Current capacity: RAM-limited only; queue.Queue() has no maxsize
- Limit: High webhook traffic could fill RAM with pending tasks before worker processes them
- Scaling path: (1) Set maxsize on Queue (line 60) to reject excess requests, (2) Implement backpressure (HTTP 503 when queue full), (3) Add metrics for queue depth

**Single worker thread CPU-bound:**
- Current capacity: One rsync process at a time
- Limit: CPU idle on worker thread while rsync runs (I/O bound); no parallelism gains possible without multi-processing
- Scaling path: Current design is acceptable; parallelism would require destination-specific locking to prevent concurrent syncs to same destination

**Log file unbounded growth:**
- Current capacity: LOG_FILE grows without rotation
- Limit: Disk fill after weeks of operation with verbose logging
- Scaling path: Implement log rotation via `RotatingFileHandler` or use systemd journal (StandardOutput=journal in service file)

## Dependencies at Risk

**discord-webhook at 1.4.0+ (unconstrained upper bound):**
- Risk: Major version changes could break send/execute API; no version pinning
- Impact: Breaking changes in discord_webhook library would break notifications silently
- Migration plan: (1) Pin version in requirements.txt (e.g., discord-webhook>=1.4.0,<2.0.0), (2) Add integration tests with mocked Discord, (3) Document supported versions

**Flask >=2.0.0 (unconstrained):**
- Risk: Flask 3.0+ could introduce breaking changes; no upper bound
- Impact: Upgrade to Flask 3.0 could require code changes without warning
- Migration plan: (1) Test against Flask 3.0, (2) Pin to Flask>=2.0.0,<3.0.0 if incompatible, (3) Add CI tests with multiple Flask versions

**prometheus_client >=0.17.0 (unconstrained):**
- Risk: Prometheus client API could change
- Impact: Metrics collection could fail silently
- Migration plan: Monitor releases; add integration tests for metrics endpoint

## Missing Critical Features

**No persistent task history:**
- Problem: Completed tasks are discarded; no audit log of what was synced when
- Blocks: Debugging failed syncs; compliance/audit requirements; task retry on failure

**No task persistence across restarts:**
- Problem: Queued tasks are lost when service restarts; data loss if crash during sync
- Blocks: Reliable delivery guarantees; recovery after crashes

**No graceful shutdown:**
- Problem: In-flight rsync processes interrupted on service stop
- Blocks: Clean deployments; data corruption risk if partial writes

**No concurrent operations per destination:**
- Problem: Cannot run multiple syncs to different destinations in parallel
- Blocks: Performance optimization; multi-destination scenarios

---

*Concerns audit: 2026-02-05*
