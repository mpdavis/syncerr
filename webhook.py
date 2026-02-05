#!/usr/bin/env python3
"""
Syncerr - Webhook-triggered rsync automation

A webhook server that triggers rsync commands for the *arr stack.
Includes request queuing to prevent concurrent rsync executions.
"""

import logging
import re
import subprocess
import threading
import time
from datetime import datetime
from queue import Queue

from flask import Flask, request, jsonify, Blueprint
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

from config import RSYNC_COMMAND, HOST, PORT, LOG_FILE, LOG_LEVEL
from notifications import send_transfer_start, send_transfer_complete, parse_rsync_stats

# Initialize Flask app
app = Flask(__name__)

# Create a blueprint with the URL prefix for reverse proxy routing
api = Blueprint('syncerr', __name__, url_prefix='/syncerr')

# Prometheus metrics
SYNCS_TOTAL = Counter(
    'syncerr_syncs_total',
    'Total number of sync operations',
    ['status']
)
SYNC_DURATION = Histogram(
    'syncerr_sync_duration_seconds',
    'Duration of sync operations in seconds',
    buckets=[30, 60, 120, 300, 600, 1800, 3600, 7200]
)
SYNC_BYTES = Counter(
    'syncerr_sync_bytes_transferred_total',
    'Total bytes transferred across all syncs'
)
SYNC_IN_PROGRESS = Gauge(
    'syncerr_sync_in_progress',
    'Whether a sync is currently in progress (1=yes, 0=no)'
)

# Set up logging
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Task queue for rsync commands
task_queue = Queue()
current_task = None
task_lock = threading.Lock()


class RsyncTask:
    """Represents an rsync task."""

    def __init__(self, task_id):
        self.task_id = task_id
        self.timestamp = datetime.now()
        self.status = 'queued'
        self.result = None
        self.error = None
        self.progress = {
            'percentage': 0,
            'transferred': '0',
            'rate': '0/s',
            'current_file': None
        }

    def to_dict(self):
        return {
            'task_id': self.task_id,
            'timestamp': self.timestamp.isoformat(),
            'status': self.status,
            'result': self.result,
            'error': self.error,
            'progress': self.progress if self.status == 'running' else None
        }


def parse_rsync_progress(line, task):
    """Parse rsync progress output and update task progress."""
    import re

    # rsync --info=progress2 format:
    # "  1,234,567  12%  123.45kB/s    0:00:12"
    # or with file info:
    # "  1,234,567  12%  123.45kB/s    0:00:12  (xfr#1, to-chk=99/100)"

    # Try to match progress line
    match = re.search(r'\s+([\d,]+)\s+(\d+)%\s+([\d.]+[kMG]?B/s)', line)
    if match:
        transferred = match.group(1)
        percentage = int(match.group(2))
        rate = match.group(3)

        task.progress['transferred'] = transferred
        task.progress['percentage'] = percentage
        task.progress['rate'] = rate

        logger.debug(f"Task {task.task_id} progress: {percentage}% - {transferred} at {rate}")


def execute_rsync(task):
    """Execute the rsync command with real-time progress tracking."""
    global current_task

    with task_lock:
        current_task = task
        task.status = 'running'
        SYNC_IN_PROGRESS.set(1)
        start_time = time.time()

    # Add progress and stats flags to rsync command
    command = RSYNC_COMMAND + ['--info=progress2', '--stats']

    logger.info(f"Starting rsync task {task.task_id}")

    # Send Discord notification for transfer start
    send_transfer_start()
    logger.info(f"Command: {' '.join(command)}")

    stdout_lines = []
    stderr_lines = []

    try:
        # Use Popen for real-time output parsing
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )

        # Read output line by line
        for line in process.stdout:
            stdout_lines.append(line)

            # Parse progress information
            parse_rsync_progress(line, task)

            # Log non-progress lines
            if line.strip() and not line.strip().startswith((' ', '\r')):
                logger.info(f"Task {task.task_id}: {line.strip()}")

        # Wait for process to complete
        returncode = process.wait()

        if returncode == 0:
            task.status = 'completed'
            task.progress['percentage'] = 100
            rsync_output = ''.join(stdout_lines)
            task.result = {
                'stdout': rsync_output,
                'stderr': '',
                'returncode': returncode
            }
            logger.info(f"Task {task.task_id} completed successfully")
            duration = time.time() - start_time
            SYNCS_TOTAL.labels(status='success').inc()
            SYNC_DURATION.observe(duration)
            # Parse transferred bytes from progress (remove commas)
            try:
                bytes_transferred = int(task.progress['transferred'].replace(',', ''))
                SYNC_BYTES.inc(bytes_transferred)
            except (ValueError, AttributeError):
                pass  # Skip if bytes can't be parsed

            # Parse rsync stats and send Discord notification
            stats = parse_rsync_stats(rsync_output)
            send_transfer_complete(stats, success=True)

        elif returncode == 23:
            # Exit code 23: partial transfer — some files could not be transferred
            # (e.g. vanished during sync, permission denied). Files that did
            # transfer are fine; this is common with live download directories.
            task.status = 'completed'
            task.progress['percentage'] = 100
            rsync_output = ''.join(stdout_lines)
            task.result = {
                'stdout': rsync_output,
                'stderr': '',
                'returncode': returncode
            }
            duration = time.time() - start_time
            SYNCS_TOTAL.labels(status='partial').inc()
            SYNC_DURATION.observe(duration)
            try:
                bytes_transferred = int(task.progress['transferred'].replace(',', ''))
                SYNC_BYTES.inc(bytes_transferred)
            except (ValueError, AttributeError):
                pass

            # Log the specific rsync error lines for diagnostics
            error_lines = [
                line.strip() for line in stdout_lines
                if re.search(r'(vanished|permission denied|error|failed|skipping)', line, re.IGNORECASE)
                and not re.search(r'(rsync error:|IO error)', line, re.IGNORECASE)
            ]
            logger.warning(f"Task {task.task_id} partial transfer (exit code 23)")
            for line in error_lines:
                logger.warning(f"Task {task.task_id} rsync: {line}")

            stats = parse_rsync_stats(rsync_output)
            send_transfer_complete(stats, success=True, partial=True)

        else:
            raise subprocess.CalledProcessError(returncode, command, ''.join(stdout_lines))

    except subprocess.CalledProcessError as e:
        task.status = 'failed'
        rsync_output = e.stdout if hasattr(e, 'stdout') else ''.join(stdout_lines)
        task.error = {
            'message': str(e),
            'stdout': rsync_output,
            'stderr': e.stderr if hasattr(e, 'stderr') else '',
            'returncode': e.returncode
        }
        logger.error(f"Task {task.task_id} failed: {e}")
        SYNCS_TOTAL.labels(status='failed').inc()
        SYNC_DURATION.observe(time.time() - start_time)

        # Send Discord notification for failed transfer
        stats = parse_rsync_stats(rsync_output)
        send_transfer_complete(stats, success=False)

    except Exception as e:
        task.status = 'failed'
        task.error = {'message': str(e)}
        logger.error(f"Task {task.task_id} encountered an error: {e}")
        SYNCS_TOTAL.labels(status='failed').inc()
        SYNC_DURATION.observe(time.time() - start_time)

        # Send Discord notification for failed transfer
        send_transfer_complete({}, success=False)

    finally:
        with task_lock:
            current_task = None
            SYNC_IN_PROGRESS.set(0)


def worker():
    """Background worker that processes rsync tasks from the queue."""
    logger.info("Worker thread started")

    while True:
        task = task_queue.get()

        if task is None:  # Shutdown signal
            break

        execute_rsync(task)
        task_queue.task_done()

    logger.info("Worker thread stopped")


# Start the worker thread
worker_thread = threading.Thread(target=worker, daemon=True)
worker_thread.start()

# Task counter for unique IDs
task_counter = 0
task_counter_lock = threading.Lock()


@api.route('/webhook', methods=['POST'])
def webhook():
    """Handle incoming webhook requests."""
    global task_counter

    with task_counter_lock:
        task_counter += 1
        task_id = task_counter

    # Create and queue the task
    task = RsyncTask(task_id)
    task_queue.put(task)

    queue_size = task_queue.qsize()
    logger.info(f"Webhook triggered - Task {task_id} queued (queue size: {queue_size})")

    return jsonify({
        'success': True,
        'message': 'Rsync task queued',
        'task': task.to_dict(),
        'queue_size': queue_size
    }), 202


@api.route('/status', methods=['GET'])
def status():
    """Get current status of the webhook service."""
    with task_lock:
        current = current_task.to_dict() if current_task else None

    return jsonify({
        'current_task': current,
        'queue_size': task_queue.qsize(),
        'total_tasks_processed': task_counter
    })


@api.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({'status': 'healthy'}), 200


@api.route('/metrics', methods=['GET'])
def metrics():
    """Prometheus metrics endpoint."""
    return generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}


# Register the blueprint
app.register_blueprint(api)


if __name__ == '__main__':
    logger.info(f"Starting syncerr service on {HOST}:{PORT}")
    logger.info(f"Rsync command: {' '.join(RSYNC_COMMAND)}")

    try:
        app.run(host=HOST, port=PORT, debug=False)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        task_queue.put(None)  # Signal worker to stop
        worker_thread.join(timeout=5)
