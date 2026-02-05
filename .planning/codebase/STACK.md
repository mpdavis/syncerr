# Technology Stack

**Analysis Date:** 2026-02-05

## Languages

**Primary:**
- Python 3.11+ (strictly required) - Core application; uses `tomllib` from stdlib (available only in 3.11+)
  - Current deployment: Python 3.9.6 (venv shows this version, though code requires 3.11+)
  - Note: `config.py` enforces Python 3.11+ requirement with runtime check on lines 11-14

**Secondary:**
- TOML - Configuration file format (via `syncerr.toml`)

## Runtime

**Environment:**
- Python 3.11+ (required; runtime enforced in `config.py`)
- systemd (for production deployment; `systemd/syncerr.service`)
- rsync (external binary dependency; must be in PATH)

**Package Manager:**
- pip
- Lockfile: No lockfile present (requirements.txt only, no poetry.lock or Pipfile.lock)

## Frameworks

**Core:**
- Flask 2.0.0+ (`webhook.py` line 16) - Web server for webhook endpoints and API
  - Routing via Blueprint pattern with `/syncerr` prefix (line 26)
  - Request/response handling for three main endpoints: `/webhook`, `/status`, `/health`

**Monitoring:**
- prometheus_client 0.17.0+ (`webhook.py` line 17, `notifications.py` imports) - Metrics export
  - Metrics: `syncerr_syncs_total`, `syncerr_sync_duration_seconds`, `syncerr_sync_bytes_transferred_total`, `syncerr_sync_in_progress`
  - Endpoint: `GET /syncerr/metrics` (line 288-291)

**Notifications:**
- discord-webhook 1.4.0+ (`requirements.txt` line 2) - Discord webhook integration
  - Lazy-loaded in `notifications.py` (lines 72, 114)
  - Used for transfer start/complete notifications with color-coded embeds

## Key Dependencies

**Critical:**
- Flask 2.0.0+ - HTTP server, Blueprint routing, JSON responses
- prometheus_client 0.17.0+ - Metrics collection and export
- discord-webhook 1.4.0+ - Discord notification delivery (optional but included)

**Infrastructure:**
- rsync (external system binary) - File synchronization execution
- Python stdlib: `subprocess`, `threading`, `queue`, `logging`, `tomllib` (3.11+)

## Configuration

**Environment:**
- Configuration via TOML file: `syncerr.toml` (git-ignored)
- Template provided: `syncerr.toml.example`
- Runtime configuration loading in `config.py` (lines 17-52)
- Environment variables:
  - `DISCORD_WEBHOOK_URL` - Optional; used in `notifications.py` lines 66, 108 for Discord notifications

**Build:**
- No build configuration (pure Python, no compilation)
- Deployment via systemd service unit: `systemd/syncerr.service`

**Key Configuration Values (from config.py):**
- `HOST` - Server bind address (default: "0.0.0.0")
- `PORT` - Server listen port (default: 5000)
- `LOG_LEVEL` - Logging verbosity (default: "INFO")
- `LOG_FILE` - Log output file (default: "syncerr.log")
- `RSYNC_COMMAND` - Command array for rsync execution (required in `[rsync]` section)
- `REQUIRE_AUTH` - Optional API key authentication
- `AUTHORIZED_KEYS` - Optional authentication keys list

## Platform Requirements

**Development:**
- Python 3.11+
- pip
- rsync binary (must be installed and in PATH)
- Access to rsync source/destination paths

**Production:**
- Python 3.11+
- systemd (Linux with systemd support)
- rsync binary
- Discord webhook URL (optional, for notifications)
- File system access for logs and configuration

---

*Stack analysis: 2026-02-05*
