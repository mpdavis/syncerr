# External Integrations

**Analysis Date:** 2026-02-05

## APIs & External Services

**Discord:**
- Discord Webhooks - Sends color-coded notifications when rsync transfers start, complete, or fail
  - SDK/Client: `discord-webhook` 1.4.0+
  - Auth: `DISCORD_WEBHOOK_URL` environment variable (optional)
  - Implementation: `notifications.py` (lines 60-157)
  - Functions:
    - `send_transfer_start()` - Sends "Transfer Started" notification (blue, line 60-93)
    - `send_transfer_complete()` - Sends "Transfer Complete" (green), "No Changes" (gray), or "Transfer Failed" (crimson) notification (line 95-157)
  - Behavior: Best-effort notification; failures log warnings but don't interrupt rsync execution (lines 91-92, 156-157)

**Prometheus Monitoring:**
- Prometheus metrics endpoint - Exposes metrics for monitoring systems
  - Implementation: `webhook.py` lines 28-46 (metrics definitions) and 288-291 (endpoint)
  - Metrics exported:
    - `syncerr_syncs_total` - Counter with `[status]` label (success/failed)
    - `syncerr_sync_duration_seconds` - Histogram with time buckets
    - `syncerr_sync_bytes_transferred_total` - Counter of total bytes transferred
    - `syncerr_sync_in_progress` - Gauge (1=running, 0=idle)
  - Endpoint: `GET /syncerr/metrics`

## Data Storage

**Databases:**
- None - Application is stateless except for in-memory task queue

**File Storage:**
- rsync destination storage - Handled entirely by external rsync command
  - Path configured in `syncerr.toml` `[rsync]` section
  - Authentication: Configured in rsync command string (e.g., SSH keys for `user@host:/path`)

**Caching:**
- None - No caching layer

**Logging:**
- Local file logging via Python `logging.FileHandler` (`webhook.py` line 53)
- Log file: Configurable via `LOG_FILE` config (default: "syncerr.log")
- systemd journal logging: stdout/stderr captured in `systemd/syncerr.service` (lines 13-14)

## Authentication & Identity

**Auth Provider:**
- Custom (optional) - Simple API key authentication
  - Implementation: Configured in `syncerr.toml` `[security]` section
  - `require_auth: bool` - Enable/disable authentication (default: false)
  - `authorized_keys: list` - List of valid API keys
  - Note: Not currently enforced in `webhook.py` (would need implementation in `@api.route('/webhook')`)

**rsync SSH Authentication:**
- SSH keys configured in rsync command (part of `RSYNC_COMMAND` in `syncerr.toml`)
- Example: `rsync -avz user@host:/source /destination` uses SSH

## Monitoring & Observability

**Error Tracking:**
- Discord notifications for transfer failures (line 200-202, 211-212 in `webhook.py`)
- Python logging (lines 49-57) with configurable log level
- Log files stored locally

**Logs:**
- Python logging framework with dual handlers:
  - `logging.FileHandler` - To `LOG_FILE` (default: "syncerr.log")
  - `logging.StreamHandler` - To stdout
- Format: `%(asctime)s - %(name)s - %(levelname)s - %(message)s` (line 51)
- Level: Configurable via `LOG_LEVEL` config (default: "INFO")

**Metrics:**
- Prometheus metrics endpoint (`GET /syncerr/metrics`)
- Metrics include sync counts, duration, bytes transferred, and in-progress status

## CI/CD & Deployment

**Hosting:**
- Generic Linux server with systemd support
- Docker deployment: Not configured
- Cloud platforms: Any Linux environment with Python 3.11+, systemd, and rsync

**CI Pipeline:**
- None detected

**Deployment:**
- systemd service unit: `systemd/syncerr.service`
- Manual installation via pip and systemd (documented in `INSTALL.md`)

## Environment Configuration

**Required env vars:**
- `DISCORD_WEBHOOK_URL` (optional) - Discord webhook URL for notifications

**Secrets location:**
- Environment variables (via systemd `Environment=` or shell exports)
- Rsync authentication (SSH keys) configured in rsync command within `syncerr.toml` (git-ignored)
- `syncerr.toml` should be git-ignored and not committed (contains rsync paths and credentials)

## Webhooks & Callbacks

**Incoming:**
- `POST /syncerr/webhook` - Receives webhook events from *arr stack (Sonarr, Radarr, Lidarr, etc.)
  - Returns HTTP 202 with task ID and queue size
  - Body: Currently accepts any POST body (no validation of source)
  - Behavior: Queues rsync task for asynchronous execution

**Outgoing:**
- Discord webhooks - Sends notifications via `discord-webhook` SDK
- No outgoing HTTP callbacks to *arr applications

## Integration Flow

```
*arr Application (Sonarr/Radarr)
    ↓
POST /syncerr/webhook
    ↓
webhook.py: queue rsync task
    ↓
worker thread: execute_rsync()
    ↓
rsync subprocess (file transfer)
    ↓
Discord webhook: send_transfer_complete()
    ↓
Prometheus metrics: update counters/histograms
```

---

*Integration audit: 2026-02-05*
