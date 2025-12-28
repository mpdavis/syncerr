# Changelog

All notable changes to syncerr will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2025-12-27

### Initial Release

#### Added
- Webhook endpoint for triggering rsync operations
- Request queuing to prevent concurrent rsync executions
- Real-time progress tracking during rsync operations
- Status monitoring endpoints
- TOML-based configuration system
- Systemd service integration
- Python 3.11+ requirement with native TOML support

#### Changed
- Migrated from Python config.py to TOML configuration
- Rebranded from "rsync webhook" to "syncerr"
- Updated API endpoints to use `/syncerr` prefix

#### Migration Notes
- Extracted from scripts repository
- Fresh repository with no git history preservation
- Complete rebrand to match *arr ecosystem naming
