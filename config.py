"""
Configuration loader for syncerr.

Loads configuration from syncerr.toml using Python's native tomllib.
"""

import sys
from pathlib import Path

# Python 3.11+ has tomllib in stdlib
if sys.version_info >= (3, 11):
    import tomllib
else:
    raise RuntimeError("syncerr requires Python 3.11 or higher for native TOML support")


def load_config(config_path: str = "syncerr.toml") -> dict:
    """
    Load configuration from TOML file.

    Args:
        config_path: Path to the TOML configuration file

    Returns:
        dict: Configuration dictionary

    Raises:
        FileNotFoundError: If config file doesn't exist
        ValueError: If required fields are missing
    """
    config_file = Path(config_path)

    if not config_file.exists():
        raise FileNotFoundError(
            f"Configuration file not found: {config_path}\n"
            f"Please create syncerr.toml based on syncerr.toml.example"
        )

    with open(config_file, "rb") as f:
        config = tomllib.load(f)

    # Validate required sections
    required_sections = ["syncerr", "rsync"]
    for section in required_sections:
        if section not in config:
            raise ValueError(f"Missing required section '{section}' in {config_path}")

    # Validate required fields
    if "command" not in config["rsync"]:
        raise ValueError("Missing required field 'rsync.command' in configuration")

    return config


# Load configuration
_config = load_config()

# Extract configuration values for backward compatibility
RSYNC_COMMAND = _config["rsync"]["command"]
if isinstance(RSYNC_COMMAND, str):
    # Split string command into list
    import shlex
    RSYNC_COMMAND = shlex.split(RSYNC_COMMAND)

# Server configuration with defaults
HOST = _config["syncerr"].get("host", "0.0.0.0")
PORT = _config["syncerr"].get("port", 5000)
LOG_LEVEL = _config["syncerr"].get("log_level", "INFO").upper()
LOG_FILE = _config["syncerr"].get("log_file", "syncerr.log")

# Security configuration (optional)
AUTHORIZED_KEYS = _config.get("security", {}).get("authorized_keys", [])
REQUIRE_AUTH = _config.get("security", {}).get("require_auth", False)
