"""Discord notification module for Syncerr transfer events."""
import logging
import os
import re
from typing import Optional

logger = logging.getLogger(__name__)


def _get_webhook_url() -> Optional[str]:
    """Get Discord webhook URL from environment."""
    return os.environ.get("DISCORD_WEBHOOK_URL")


def _format_bytes(size_bytes: int) -> str:
    """Format bytes as human-readable string."""
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def parse_rsync_stats(output: str) -> dict:
    """Parse rsync --stats output for notification data.

    Args:
        output: Raw rsync stdout/stderr containing --stats output

    Returns:
        Dict with keys: file_count, files_transferred, total_size_bytes
    """
    stats = {}

    # Match: Number of files: 123 (or with breakdown like "123 (reg: 100, dir: 23)")
    files_match = re.search(r"Number of files: ([\d,]+)", output)
    if files_match:
        stats["file_count"] = int(files_match.group(1).replace(",", ""))

    # Match: Number of regular files transferred: 45
    transferred_match = re.search(
        r"Number of (?:regular )?files transferred: ([\d,]+)", output
    )
    if transferred_match:
        stats["files_transferred"] = int(transferred_match.group(1).replace(",", ""))

    # Match: Total transferred file size: 1,234,567 bytes
    size_match = re.search(r"Total transferred file size: ([\d,]+)", output)
    if size_match:
        stats["total_size_bytes"] = int(size_match.group(1).replace(",", ""))

    return stats


def send_transfer_start(task_id: str) -> None:
    """Send Discord notification when transfer starts.

    Args:
        task_id: Unique identifier for the transfer task
    """
    webhook_url = _get_webhook_url()
    if not webhook_url:
        logger.debug("DISCORD_WEBHOOK_URL not set, skipping start notification")
        return

    try:
        from discord_webhook import DiscordEmbed, DiscordWebhook

        webhook = DiscordWebhook(
            url=webhook_url,
            rate_limit_retry=True,
            username="Syncerr",
        )
        embed = DiscordEmbed(
            title="Transfer Started",
            description="Syncing files from seedbox",
            color="ffa500",  # Orange
        )
        embed.add_embed_field(name="Task ID", value=str(task_id), inline=True)
        embed.set_timestamp()
        webhook.add_embed(embed)
        webhook.execute()
        logger.info(f"Sent transfer start notification for task {task_id}")
    except Exception as e:
        # Best-effort notification - don't break rsync on notification failure
        logger.warning(f"Failed to send start notification: {e}")


def send_transfer_complete(
    task_id: str,
    success: bool,
    stats: Optional[dict] = None,
    error_message: Optional[str] = None,
) -> None:
    """Send Discord notification when transfer completes.

    Args:
        task_id: Unique identifier for the transfer task
        success: Whether the transfer completed successfully
        stats: Optional dict from parse_rsync_stats() with file_count, files_transferred, total_size_bytes
        error_message: Optional error message if transfer failed
    """
    webhook_url = _get_webhook_url()
    if not webhook_url:
        logger.debug("DISCORD_WEBHOOK_URL not set, skipping complete notification")
        return

    try:
        from discord_webhook import DiscordEmbed, DiscordWebhook

        webhook = DiscordWebhook(
            url=webhook_url,
            rate_limit_retry=True,
            username="Syncerr",
        )

        if success:
            embed = DiscordEmbed(
                title="Transfer Complete",
                description="Files synced successfully from seedbox",
                color="00ff00",  # Green
            )
            embed.add_embed_field(name="Task ID", value=str(task_id), inline=True)

            if stats:
                files_transferred = stats.get("files_transferred", 0)
                total_size = stats.get("total_size_bytes", 0)
                embed.add_embed_field(
                    name="Files Transferred",
                    value=str(files_transferred),
                    inline=True,
                )
                embed.add_embed_field(
                    name="Total Size",
                    value=_format_bytes(total_size),
                    inline=True,
                )
        else:
            embed = DiscordEmbed(
                title="Transfer Failed",
                description=error_message or "Unknown error",
                color="ff0000",  # Red
            )
            embed.add_embed_field(name="Task ID", value=str(task_id), inline=True)

        embed.set_timestamp()
        webhook.add_embed(embed)
        webhook.execute()
        logger.info(f"Sent transfer complete notification for task {task_id} (success={success})")
    except Exception as e:
        # Best-effort notification - don't break on notification failure
        logger.warning(f"Failed to send complete notification: {e}")
