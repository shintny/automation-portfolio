# 03 — API-to-CSV & Webhook Sync Pipeline

Idempotent sync worker with exponential backoff retries, persistent ID deduplication (`sync_state.json`), CSV export, optional webhook forwarding, and structured JSON logs.

## Run
```bash
# Dry run
python webhook_sync.py --once --dry-run

# Live sync to CSV
python webhook_sync.py --once --csv-out synced_records.csv
```
