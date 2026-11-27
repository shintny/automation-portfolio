#!/usr/bin/env python3
"""Resilient API-to-CSV & Webhook Sync Pipeline (Pure Python 3 Stdlib)."""

from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.request
from pathlib import Path

DEFAULT_API = "https://jsonplaceholder.typicode.com/posts?_limit=5"


def log_json(level: str, event: str, **fields: object) -> None:
    print(json.dumps({"level": level, "event": event, **fields}, ensure_ascii=False))


def request_with_retry(url: str, data: bytes | None = None, retries: int = 3) -> bytes:
    """HTTP GET/POST with exponential backoff retry."""
    for attempt in range(1, retries + 1):
        try:
            headers = {"User-Agent": "WebhookSync/1.0"}
            if data is not None:
                headers["Content-Type"] = "application/json"
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.read()
        except Exception as exc:
            if attempt == retries:
                raise
            wait = 2 ** (attempt - 1)
            log_json("WARN", "http_retry", attempt=attempt, wait_sec=wait, error=str(exc))
            time.sleep(wait)
    return b""


def sync_once(api_url: str, csv_path: Path, state_path: Path, webhook_url: str, dry_run: bool) -> int:
    """Fetch records, deduplicate against state_path, append CSV, and optionally POST webhook."""
    seen: set[str] = set()
    if state_path.exists():
        seen = set(json.loads(state_path.read_text(encoding="utf-8")))

    records = json.loads(request_with_retry(api_url).decode("utf-8"))
    if not isinstance(records, list):
        records = [records]

    new_rows = [r for r in records if str(r.get("id")) not in seen]
    if not new_rows:
        log_json("INFO", "sync_noop", fetched=len(records), new=0)
        return 0

    if not dry_run:
        write_header = not csv_path.exists()
        with csv_path.open("a", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            if write_header:
                writer.writerow(["id", "title", "user_id"])
            for r in new_rows:
                writer.writerow([r.get("id"), str(r.get("title", ""))[:120], r.get("userId", "")])

        if webhook_url:
            payload = json.dumps({"count": len(new_rows), "items": new_rows}).encode("utf-8")
            request_with_retry(webhook_url, data=payload)

        seen.update(str(r.get("id")) for r in new_rows)
        state_path.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")

    log_json("INFO", "sync_complete", fetched=len(records), new=len(new_rows), dry_run=dry_run)
    return len(new_rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="API-to-CSV & Webhook sync with retry & dedup")
    parser.add_argument("--api-url", default=DEFAULT_API)
    parser.add_argument("--csv-out", default="synced_records.csv")
    parser.add_argument("--state-file", default="sync_state.json")
    parser.add_argument("--webhook-url", default="")
    parser.add_argument("--interval", type=int, default=60)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    while True:
        sync_once(args.api_url, Path(args.csv_out), Path(args.state_file), args.webhook_url, args.dry_run)
        if args.once:
            return 0
        time.sleep(max(10, args.interval))


if __name__ == "__main__":
    raise SystemExit(main())
