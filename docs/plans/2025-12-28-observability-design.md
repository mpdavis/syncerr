# Syncerr Observability Design

## Goal

Add Prometheus metrics to syncerr for alerting on sync failures and visualizing sync activity in Grafana.

## Metrics

Expose on `/syncerr/metrics` endpoint:

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `syncerr_syncs_total` | Counter | `status=success\|failed` | Total syncs completed |
| `syncerr_sync_duration_seconds` | Histogram | - | Sync duration distribution |
| `syncerr_sync_bytes_transferred_total` | Counter | - | Total bytes transferred |
| `syncerr_sync_in_progress` | Gauge | - | 1 if sync running, 0 if idle |

## Implementation

### Syncerr Changes

1. Add `prometheus_client` to `requirements.txt`
2. Add metrics instrumentation to `webhook.py`:
   - Initialize metrics at module level
   - Update `syncerr_sync_in_progress` gauge when task starts/ends
   - On task completion: increment `syncerr_syncs_total` with status label, observe duration, add bytes transferred
3. Add `/syncerr/metrics` route using `prometheus_client.generate_latest()`

### Prometheus Configuration

Add scrape job to `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: 'syncerr'
    static_configs:
      - targets: ['<syncerr-host>:5000']
    metrics_path: '/syncerr/metrics'
    scrape_interval: 15s
```

### Alert Rules

```yaml
groups:
  - name: syncerr
    rules:
      - alert: SyncerrSyncFailed
        expr: increase(syncerr_syncs_total{status="failed"}[5m]) > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "Syncerr sync failed"
          description: "A sync operation failed in the last 5 minutes"

      - alert: SyncerrDown
        expr: up{job="syncerr"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Syncerr service is down"
```

## Grafana Dashboard

| Panel | Visualization | Query |
|-------|---------------|-------|
| Sync Status | Stat | `syncerr_sync_in_progress` |
| Total Syncs | Stat | `syncerr_syncs_total` |
| Failure Rate | Gauge | `rate(syncerr_syncs_total{status="failed"}[1h]) / rate(syncerr_syncs_total[1h])` |
| Sync Duration (p95) | Time series | `histogram_quantile(0.95, rate(syncerr_sync_duration_seconds_bucket[1h]))` |
| Data Transferred | Stat | `syncerr_sync_bytes_transferred_total` |
| Recent Syncs | Time series | `increase(syncerr_syncs_total[5m])` stacked by status |

## Dependencies

- `prometheus_client` Python package (add to requirements.txt)
