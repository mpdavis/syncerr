# Syncerr Installation Guide

This guide explains how to run syncerr as a systemd service that starts automatically on boot and restarts on failure.

## Prerequisites

- Linux system with systemd (most modern distributions)
- Python 3.11 or higher (required for native TOML support)
- rsync installed and accessible
- sudo/root access

## Standard Installation Location

The recommended location is **`/opt/syncerr/`** which follows the Filesystem Hierarchy Standard (FHS) for third-party applications. This allows you to manage updates via git pull rather than copying files.

## Installation Steps

### 1. Clone repository to /opt

```bash
# Clone the repository directly to /opt
sudo git clone https://github.com/YOUR_USERNAME/syncerr.git /opt/syncerr

# Set ownership to your user
sudo chown -R $USER:$USER /opt/syncerr

# Navigate to syncerr directory
cd /opt/syncerr

# Create virtual environment
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
deactivate
```

### 2. Configure Syncerr

Copy the example configuration:
```bash
cp syncerr.toml.example syncerr.toml
```

Edit `syncerr.toml` with your settings:
```bash
nano syncerr.toml
```

Configure your rsync command:
```toml
[syncerr]
host = "0.0.0.0"
port = 5000
log_level = "INFO"

[rsync]
command = "rsync -avz --progress /your/source/ user@host:/your/destination/"
timeout = 3600

[security]
require_auth = false
authorized_keys = []
```

**Important:** The `syncerr.toml` file is git-ignored by default as it may contain sensitive paths or credentials.

### 3. Create log directory

```bash
sudo mkdir -p /var/log/syncerr
sudo chown $USER:$USER /var/log/syncerr
```

### 4. Configure the systemd service

Edit `systemd/syncerr.service` and update the username:

- Replace `YOUR_USERNAME` with your actual username (both User and Group)

The paths should point to `/opt/syncerr/` location.

**Example:**
```ini
User=michael
Group=michael
WorkingDirectory=/opt/syncerr
Environment="PATH=/opt/syncerr/venv/bin:/usr/local/bin:/usr/bin:/bin"
ExecStart=/opt/syncerr/venv/bin/python webhook.py
```

If you chose a different installation path, update WorkingDirectory, Environment PATH, and ExecStart accordingly.

### 5. Install the service

```bash
# Create symlink to service file in systemd directory
sudo ln -s /opt/syncerr/systemd/syncerr.service /etc/systemd/system/syncerr.service

# Reload systemd to recognize the new service
sudo systemctl daemon-reload

# Enable the service to start on boot
sudo systemctl enable syncerr

# Start the service now
sudo systemctl start syncerr
```

**Note:** Using a symlink instead of copying allows you to update the service file via git pull without manually copying it again.

## Managing the Service

### Check service status
```bash
sudo systemctl status syncerr
```

### Start the service
```bash
sudo systemctl start syncerr
```

### Stop the service
```bash
sudo systemctl stop syncerr
```

### Restart the service
```bash
sudo systemctl restart syncerr
```

### View logs
```bash
# Live tail of logs
sudo journalctl -u syncerr -f

# Or view the log files directly
tail -f /var/log/syncerr/syncerr.log
tail -f /var/log/syncerr/syncerr-error.log
```

### Disable auto-start on boot
```bash
sudo systemctl disable syncerr
```

## Testing

After starting the service, test it:

```bash
# Check service is running
sudo systemctl status syncerr

# Test health endpoint
curl http://localhost:5000/syncerr/health

# Trigger webhook
curl -X POST http://localhost:5000/syncerr/webhook

# Check logs
sudo journalctl -u syncerr -n 50
```

## Troubleshooting

### Service fails to start

Check the logs:
```bash
sudo journalctl -u syncerr -n 100
```

Common issues:
- **Wrong paths**: Verify WorkingDirectory and ExecStart in the service file
- **Permission issues**: Ensure the user has access to the working directory
- **Port already in use**: Check if port 5000 is available (`sudo ss -tlnp | grep 5000`)
- **Missing dependencies**: Ensure Flask is installed in the venv
- **Missing configuration**: Ensure syncerr.toml exists with required fields

### Service crashes and doesn't restart

The service is configured to restart automatically with `Restart=always`. Check:
```bash
sudo systemctl status syncerr
sudo journalctl -u syncerr -n 100
```

### Can't access webhook from network

- Check firewall: `sudo ufw status` (allow port 5000 if needed)
- Verify the service is listening: `sudo ss -tlnp | grep 5000`
- Check reverse proxy configuration

## Updating the Service

When updates are pushed to the repository:

```bash
# Navigate to the repository
cd /opt/syncerr

# Pull the latest changes
git pull

# If dependencies changed, update them
source venv/bin/activate
pip install -r requirements.txt
deactivate

# If the service file was modified, reload systemd
sudo systemctl daemon-reload

# Restart the service to apply changes
sudo systemctl restart syncerr

# Verify it's running
sudo systemctl status syncerr
```

**Quick update (most common case):**
```bash
cd /opt/syncerr && git pull && sudo systemctl restart syncerr
```

## Uninstalling

```bash
# Stop and disable the service
sudo systemctl stop syncerr
sudo systemctl disable syncerr

# Remove service symlink
sudo rm /etc/systemd/system/syncerr.service

# Reload systemd
sudo systemctl daemon-reload
```

## Standard Installation Locations

Different paths you might see and when to use them:

| Path | Use Case | Notes |
|------|----------|-------|
| `/opt/syncerr/` | **Recommended** - Production system service | Cloned from git, easy updates via pull |
| `/usr/local/lib/syncerr/` | Alternative production location | For locally compiled/installed software |
| `/home/user/syncerr/` | Development or personal use | Not ideal for system services |
| `/srv/syncerr/` | Service data directory | Sometimes used for web services |

For a production webhook service with git-based updates, **`/opt/syncerr/`** is the recommended choice.

## Alternative: Running with Screen/tmux (Not Recommended)

If you don't have systemd access, you can run syncerr in screen/tmux:

```bash
# Using screen
screen -S syncerr
cd /opt/syncerr
source venv/bin/activate
python webhook.py
# Press Ctrl+A, then D to detach

# Reattach later
screen -r syncerr
```

However, this won't auto-restart on failure or survive system reboots.
