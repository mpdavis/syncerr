# Syncerr

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Webhook-triggered rsync automation for the \*arr stack**

Syncerr is a lightweight webhook service that triggers rsync operations on demand. Perfect for automating file transfers when media is downloaded by Sonarr, Radarr, or other \*arr applications.

## Features

- 🎯 **Webhook endpoint** for triggering rsync operations
- 📊 **Real-time progress tracking** during rsync execution
- 🔄 **Request queuing** to prevent concurrent operations
- 📈 **Status monitoring** endpoints for queue and current task
- ⚙️ **TOML configuration** for easy deployment with Ansible
- 🔧 **Systemd integration** for production deployments
- 🐍 **Python 3.11+** with native TOML support

## Quick Start

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/syncerr.git
cd syncerr

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure syncerr
cp syncerr.toml.example syncerr.toml
# Edit syncerr.toml with your rsync command and preferences

# Run the service
python webhook.py
```

The service will start on `http://localhost:5000` by default.

## Configuration

Syncerr uses TOML for configuration. Copy `syncerr.toml.example` to `syncerr.toml` and customize:

```toml
[syncerr]
host = "0.0.0.0"
port = 5000
log_level = "INFO"

[rsync]
command = "rsync -avz --progress /source/ user@host:/destination/"
timeout = 3600

[security]
require_auth = false
authorized_keys = []
```

See `syncerr.toml.example` for full documentation.

## API Endpoints

### POST /syncerr/webhook
Trigger a new rsync operation.

**Response:**
```json
{
  "success": true,
  "message": "Rsync task queued",
  "task": {
    "task_id": 1,
    "status": "queued",
    "timestamp": "2025-12-27T10:30:00"
  },
  "queue_size": 1
}
```

### GET /syncerr/status
Get current service status.

**Response:**
```json
{
  "current_task": {
    "task_id": 1,
    "status": "running",
    "progress": {
      "percentage": 45,
      "transferred": "1,234,567",
      "rate": "2.5MB/s"
    }
  },
  "queue_size": 0,
  "total_tasks_processed": 42
}
```

### GET /syncerr/health
Health check endpoint.

**Response:**
```json
{
  "status": "healthy"
}
```

## Installation

For detailed installation instructions including systemd service setup, see [INSTALL.md](INSTALL.md).

## Integration with \*arr Applications

Configure your \*arr application to call the webhook when downloads complete:

**Example for qBittorrent:**
```bash
# Add to qBittorrent: Tools > Options > Downloads > Run external program
curl -X POST http://localhost:5000/syncerr/webhook
```

**Example for Sonarr/Radarr:**
Set up a custom script connection that calls:
```bash
curl -X POST http://syncerr.yourdomain.com/syncerr/webhook
```

## Future Improvements

The following enhancements are planned for future releases:

- **Enhanced health checks** - Detailed health metrics endpoint
- **Prometheus metrics** - Export metrics for monitoring
- **Docker support** - Official Docker image and docker-compose setup
- **Multiple rsync profiles** - Configure and trigger different rsync commands
- **Retry logic** - Automatic retry with exponential backoff for failed transfers
- **Web UI** - Browser-based monitoring and configuration interface

## Requirements

- Python 3.11 or higher (for native TOML support)
- rsync installed and accessible in PATH
- Network connectivity between source and destination

## License

MIT License - see [LICENSE](LICENSE) for details.

## Contributing

This is a personal utility project, but suggestions and bug reports are welcome via GitHub issues.
