# Codebase Structure

**Analysis Date:** 2026-02-05

## Directory Layout

```
/Users/michael/git/syncerr/
├── __init__.py              # Package initialization, version declaration
├── webhook.py               # Flask HTTP API, task queue, worker thread, RsyncTask class
├── config.py                # TOML configuration loader, module-level constants
├── notifications.py         # Discord webhook client, rsync stats parser
├── syncerr.toml.example     # Configuration template (git-ignored: syncerr.toml)
├── requirements.txt         # Python dependencies
├── systemd/
│   └── syncerr.service      # Systemd unit file for production deployment
├── docs/                    # Documentation and planning
│   └── plans/               # Design documents and implementation plans
├── README.md                # Project overview and quick start
├── INSTALL.md               # Installation and deployment guide
├── CHANGELOG.md             # Version history and release notes
└── LICENSE                  # MIT license
```

## Directory Purposes

**Project Root (`/Users/michael/git/syncerr/`):**
- Purpose: Flask web application for webhook-triggered rsync automation
- Contains: Core application code, configuration, runtime artifacts
- Key files: `webhook.py` (main app), `config.py` (configuration), `notifications.py` (integrations)

**`systemd/`:**
- Purpose: Production deployment configuration for Linux systemd init system
- Contains: Unit file defining service start/stop behavior, logging, resource constraints
- Key files: `syncerr.service` (service definition)

**`docs/`:**
- Purpose: Documentation and planning artifacts
- Contains: Installation guides, design documents, changelog
- Key files: `README.md`, `INSTALL.md`, `CHANGELOG.md`

**`docs/plans/`:**
- Purpose: Archive of phase design and implementation plans
- Contains: Observability design, feature planning documents
- Key files: Timestamped markdown files for reference

## Key File Locations

**Entry Points:**

- `webhook.py` (lines 298-307): Application entry point, Flask server startup, worker thread initialization
- `systemd/syncerr.service` (line 11): ExecStart entry point for systemd: `/opt/syncerr/venv/bin/python webhook.py`

**Configuration:**

- `config.py`: TOML file loader with module-level exports (HOST, PORT, RSYNC_COMMAND, LOG_LEVEL, LOG_FILE, AUTHORIZED_KEYS, REQUIRE_AUTH)
- `syncerr.toml.example`: Configuration template showing all available settings and defaults
- `syncerr.toml` (git-ignored): Runtime configuration file created by user

**Core Logic:**

- `webhook.py`: Main application with 308 lines:
  - Lines 22-26: Flask app and Blueprint initialization
  - Lines 28-46: Prometheus metrics definitions
  - Lines 59-89: RsyncTask class definition
  - Lines 92-112: rsync progress parsing function
  - Lines 115-217: execute_rsync() function for subprocess execution
  - Lines 220-232: worker() function for background task processing
  - Lines 245-266: webhook() endpoint handler
  - Lines 269-279: status() endpoint handler
  - Lines 282-285: health() endpoint handler
  - Lines 288-291: metrics() endpoint handler

- `notifications.py`: Discord integration with 157 lines:
  - Lines 23-48: parse_rsync_stats() for extracting transfer metrics
  - Lines 51-57: format_bytes() utility for human-readable output
  - Lines 60-92: send_transfer_start() for initial notification
  - Lines 95-157: send_transfer_complete() for completion notification

**Testing:**

- No test files present in codebase (tests not yet implemented)
- Manual testing via curl commands documented in CLAUDE.md

**Dependencies:**

- `requirements.txt`: Flask>=2.0.0, discord-webhook>=1.4.0, prometheus_client>=0.17.0

## Naming Conventions

**Files:**

- Lowercase with underscores: `webhook.py`, `config.py`, `notifications.py`, `__init__.py`
- Example configs with `.example` suffix: `syncerr.toml.example`
- Documentation in uppercase markdown: `README.md`, `INSTALL.md`, `CHANGELOG.md`

**Functions:**

- Lowercase with underscores: `parse_rsync_progress()`, `execute_rsync()`, `send_transfer_start()`, `load_config()`
- Snake_case for function and variable names throughout (PEP 8 compliant)

**Variables:**

- Module-level constants in UPPERCASE: `RSYNC_COMMAND`, `HOST`, `PORT`, `LOG_FILE`, `LOG_LEVEL`, `COLORS`
- Instance variables in lowercase: `task_id`, `timestamp`, `status`, `progress`, `task_counter`
- Protected variables with underscore prefix: `_config` (private module variable in config.py)

**Classes:**

- PascalCase: `RsyncTask`
- Simple data container with attributes and to_dict() serialization method

**Routes:**

- Lowercase with forward slashes, prefixed with blueprint: `/syncerr/webhook`, `/syncerr/status`, `/syncerr/health`, `/syncerr/metrics`

## Where to Add New Code

**New Feature (e.g., authentication, rate limiting):**
- Primary code: `webhook.py` (add route decorators, helper functions)
- Configuration: `config.py` (add config section and validation)
- Tests: Create `test_webhook.py` (not yet present, follow pytest conventions)

**New Notification Integration (e.g., Slack instead of Discord):**
- Implementation: `notifications.py` (add new send_*_slack() functions)
- Configuration: `config.py` (add slack section with webhook_url)
- Call site: `webhook.py` lines 131, 183, 202 (add calls alongside Discord notifications)

**Utility Functions (e.g., new parsing logic):**
- Shared helpers: `notifications.py` (already contains parse_rsync_stats and format_bytes utilities)
- Task-specific logic: Add to `webhook.py` near related functions (e.g., parse_rsync_progress near execute_rsync)

**New Endpoint:**
- Location: `webhook.py`, add new function decorated with `@api.route()` with appropriate HTTP method
- Blueprint context: Always under `/syncerr` prefix (line 26)
- Example pattern: See `webhook()`, `status()`, `health()`, `metrics()` implementations (lines 245-291)

## Special Directories

**`venv/`:**
- Purpose: Python virtual environment (development only)
- Generated: Yes (created by `python3 -m venv venv`)
- Committed: No (git-ignored in `.gitignore`)
- Note: Not included in production deployment; systemd service uses `/opt/syncerr/venv`

**`.git/`:**
- Purpose: Git version control repository metadata
- Generated: Yes (by git init)
- Committed: N/A (internal git metadata)

**`.idea/`:**
- Purpose: PyCharm IDE project configuration
- Generated: Yes (by PyCharm)
- Committed: No (developer IDE settings)

**`.planning/`:**
- Purpose: GSD planning artifacts and codebase analysis documents
- Generated: Yes (by `/gsd:map-codebase` orchestrator)
- Committed: Yes (version-controlled analysis for team reference)
- Note: Contains ARCHITECTURE.md, STRUCTURE.md, and other focus-area documents

**`docs/`:**
- Purpose: User-facing documentation and design artifacts
- Generated: No (manually created and maintained)
- Committed: Yes (part of repository)

## Configuration File Locations

**Runtime Configuration:**
- Location: `syncerr.toml` (created by user from example)
- Loaded by: `config.py` line 56
- Format: TOML with [syncerr], [rsync], [security] sections
- Sections:
  - `[syncerr]`: host, port, log_level, log_file
  - `[rsync]`: command, timeout
  - `[security]`: require_auth, authorized_keys

**Example/Reference Configuration:**
- Location: `syncerr.toml.example` (committed to repository)
- Purpose: Template for users to copy and customize
- Contains: All available options with defaults and comments

**Logging Output:**
- Default location: `syncerr.log` (configured in config.py line 69)
- Systemd redirection: `/var/log/syncerr/syncerr.log` and `/var/log/syncerr/syncerr-error.log` (systemd/syncerr.service lines 18-19)

## Module Dependencies

**webhook.py imports:**
- Standard library: logging, subprocess, threading, time, datetime, queue
- Flask framework: Flask, request, jsonify, Blueprint
- Prometheus: Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
- Local: config (RSYNC_COMMAND, HOST, PORT, LOG_FILE, LOG_LEVEL), notifications (send_transfer_start, send_transfer_complete, parse_rsync_stats)

**config.py imports:**
- Standard library: sys, pathlib, tomllib (Python 3.11+)
- Conditional: shlex (imported only when needed for string splitting)

**notifications.py imports:**
- Standard library: os, re, logging
- External: discord_webhook (imported within try-except blocks for graceful degradation)

---

*Structure analysis: 2026-02-05*
