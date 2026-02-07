"""
Syncerr - Discord notification module

Sends color-coded Discord notifications for rsync transfer events.
"""

import os
import re

import structlog

logger = structlog.get_logger(__name__)

# Color palette for notification types (hex strings without # prefix)
COLORS = {
    'start': '3498db',      # Blue (#3498DB) - transfer started
    'success': '00ff00',    # Green (#00FF00) - transfer complete
    'error': 'dc143c',      # Crimson (#DC143C) - transfer failed
    'warning': 'ffff00',    # Yellow (#FFFF00) - partial failure (reserved)
    'empty': '808080',      # Gray (#808080) - 0 files transferred
}


def parse_rsync_stats(output: str) -> dict:
    """
    Parse rsync --stats output to extract transfer metrics.

    Args:
        output: Full rsync stdout/stderr output

    Returns:
        dict with 'files_transferred' and 'total_size_bytes' keys
    """
    stats = {
        'files_transferred': 0,
        'total_size_bytes': 0,
    }

    # Match "Number of regular files transferred: X"
    files_match = re.search(r'Number of regular files transferred:\s*([\d,]+)', output)
    if files_match:
        stats['files_transferred'] = int(files_match.group(1).replace(',', ''))

    # Match "Total transferred file size: X bytes" or "X,XXX bytes"
    size_match = re.search(r'Total transferred file size:\s*([\d,]+)', output)
    if size_match:
        stats['total_size_bytes'] = int(size_match.group(1).replace(',', ''))

    return stats


def format_bytes(num_bytes: int) -> str:
    """Format bytes into human-readable string."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if abs(num_bytes) < 1024.0:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024.0
    return f"{num_bytes:.1f} PB"


def send_transfer_start() -> None:
    """
    Send a Discord notification when a transfer starts.

    Uses blue color (#3498DB) and "Syncerr: Transfer Started" title.
    """
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")
    if not webhook_url:
        logger.debug("notification_skipped", reason="DISCORD_WEBHOOK_URL not set")
        return

    try:
        from discord_webhook import DiscordWebhook, DiscordEmbed

        webhook = DiscordWebhook(
            url=webhook_url,
            rate_limit_retry=True,
            username="Syncerr"
        )

        embed = DiscordEmbed(
            title="Syncerr: Transfer Started",
            description="Rsync transfer in progress...",
            color=COLORS['start']
        )

        webhook.add_embed(embed)
        webhook.execute()
        logger.info("notification_sent", notification_type="transfer_start")

    except Exception as e:
        # Best-effort notification - don't break rsync on notification failure
        logger.warning("notification_failed", notification_type="transfer_start", error=str(e))


def send_transfer_complete(stats: dict, success: bool, partial: bool = False) -> None:
    """
    Send a Discord notification when a transfer completes.

    Colors:
        - Green (#00FF00): Successful transfer with files transferred
        - Gray (#808080): Successful transfer with 0 files (no changes)
        - Yellow (#FFFF00): Partial transfer (exit code 23 — some files skipped)
        - Crimson (#DC143C): Failed transfer

    Args:
        stats: dict with 'files_transferred' and 'total_size_bytes' keys
        success: True if rsync completed successfully, False otherwise
        partial: True if rsync exited with code 23 (partial transfer)
    """
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")
    if not webhook_url:
        logger.debug("notification_skipped", reason="DISCORD_WEBHOOK_URL not set")
        return

    try:
        from discord_webhook import DiscordWebhook, DiscordEmbed

        # Determine color and title based on outcome
        if partial:
            color = COLORS['warning']
            title = "Syncerr: Partial Transfer"
        elif success and stats.get('files_transferred', 0) == 0:
            color = COLORS['empty']
            title = "Syncerr: No Changes"
        elif success:
            color = COLORS['success']
            title = "Syncerr: Transfer Complete"
        else:
            color = COLORS['error']
            title = "Syncerr: Transfer Failed"

        webhook = DiscordWebhook(
            url=webhook_url,
            rate_limit_retry=True,
            username="Syncerr"
        )

        embed = DiscordEmbed(
            title=title,
            color=color
        )

        # Add stats fields
        embed.add_embed_field(
            name="Files",
            value=str(stats.get('files_transferred', 0)),
            inline=True
        )
        embed.add_embed_field(
            name="Size",
            value=format_bytes(stats.get('total_size_bytes', 0)),
            inline=True
        )

        webhook.add_embed(embed)
        webhook.execute()
        logger.info("notification_sent", notification_type="transfer_complete", title=title)

    except Exception as e:
        # Best-effort notification - don't break rsync on notification failure
        logger.warning("notification_failed", notification_type="transfer_complete", error=str(e))
