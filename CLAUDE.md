# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Syncerr is a webhook-triggered rsync automation service for the *arr stack (Sonarr, Radarr, etc.). When media applications complete downloads, they call the webhook endpoint, which queues and executes rsync commands to sync files to a destination.

## Commands

```bash
# Setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp syncerr.toml.example syncerr.toml

# Run (development)
python webhook.py

# Run (production via systemd)
sudo systemctl start syncerr
sudo systemctl status syncerr
sudo journalctl -u syncerr -f

# Test endpoints
curl http://localhost:5000/syncerr/health
curl -X POST http://localhost:5000/syncerr/webhook
curl http://localhost:5000/syncerr/status
curl http://localhost:5000/syncerr/metrics
```

## Architecture

```
webhook.py (Flask app)
    ├── POST /syncerr/webhook → Creates RsyncTask, adds to Queue
    ├── GET /syncerr/status   → Returns current task progress
    ├── GET /syncerr/health   → Health check
    └── GET /syncerr/metrics  → Prometheus metrics (sync counts, duration, bytes)
          │
          ▼
    task_queue (Queue.Queue)
          │
          ▼
    worker thread (daemon)
          │
          ▼
    execute_rsync() → subprocess.Popen → rsync --info=progress2
```

**Key design decisions:**
- Single background worker thread processes tasks sequentially (prevents concurrent rsync conflicts)
- Webhook returns HTTP 202 immediately; rsync runs asynchronously
- Real-time progress parsing via regex from rsync `--info=progress2` output
- Thread-safe task state updates using `threading.Lock`
- Flask Blueprint with `/syncerr` prefix for reverse proxy compatibility

## Code Structure

- `webhook.py` - Flask application, routes, worker thread, RsyncTask class
- `config.py` - TOML config loader, exports module-level constants (HOST, PORT, RSYNC_COMMAND, etc.)
- `syncerr.toml` - Runtime configuration (git-ignored, contains rsync paths)
- `systemd/syncerr.service` - Systemd unit file for production deployment

## Requirements

- Python 3.11+ (required for stdlib `tomllib`)
- Flask, prometheus_client (see requirements.txt)
- rsync binary in PATH
