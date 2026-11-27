#!/usr/bin/env python3
"""Real-time Price Monitor & CSV Exporter (Pure Python 3 Stdlib)."""

from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BINANCE_TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"


def fetch_tickers(symbols: list[str], mock: bool = False) -> list[dict[str, object]]:
    """Fetch 24h market stats from Binance public REST API or return mock fixture."""
    if mock:
        return [
            {"symbol": "BTCUSDT", "lastPrice": "92450.00", "priceChangePercent": "3.42", "quoteVolume": "1823400000"},
            {"symbol": "ETHUSDT", "lastPrice": "3180.50", "priceChangePercent": "-1.15", "quoteVolume": "940200000"},
            {"symbol": "SOLUSDT", "lastPrice": "184.20", "priceChangePercent": "6.10", "quoteVolume": "412000000"},
        ]

    want = {s.upper().strip() for s in symbols}
    req = urllib.request.Request(BINANCE_TICKER_URL, headers={"User-Agent": "PriceMonitorPortfolio/1.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return [row for row in data if row.get("symbol") in want]


def export_csv(rows: list[dict[str, object]], out_path: Path, threshold_pct: float) -> list[dict[str, object]]:
    """Append timestamped rows to CSV and return entries breaching threshold_pct."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    file_exists = out_path.exists()
    alerts: list[dict[str, object]] = []

    with out_path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if not file_exists:
            writer.writerow(["timestamp_utc", "symbol", "price_usd", "change_24h_pct", "quote_volume_usd", "alert"])
        for row in rows:
            sym = str(row.get("symbol", ""))
            price = float(row.get("lastPrice", 0) or 0)
            chg = float(row.get("priceChangePercent", 0) or 0)
            vol = float(row.get("quoteVolume", 0) or 0)
            hit = abs(chg) >= threshold_pct
            writer.writerow([now, sym, f"{price:.4f}", f"{chg:.2f}", f"{vol:.2f}", "ALERT" if hit else "OK"])
            if hit:
                alerts.append({"symbol": sym, "price": price, "change_pct": chg})
    return alerts


def main() -> int:
    parser = argparse.ArgumentParser(description="Monitor crypto prices & export CSV alerts")
    parser.add_argument("--symbols", default="BTCUSDT,ETHUSDT,SOLUSDT", help="Comma-separated symbols")
    parser.add_argument("--threshold", type=float, default=2.5, help="24h percent change alert threshold")
    parser.add_argument("--interval", type=int, default=60, help="Polling interval in seconds")
    parser.add_argument("--out", default="prices_report.csv", help="Output CSV file path")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    parser.add_argument("--mock", action="store_true", help="Use offline mock payload for testing")
    args = parser.parse_args()

    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    out_path = Path(args.out)

    while True:
        rows = fetch_tickers(symbols, mock=args.mock)
        alerts = export_csv(rows, out_path, args.threshold)
        print(f"[MONITOR] Exported {len(rows)} symbols -> {out_path} | Alerts(>={args.threshold}%): {len(alerts)}")
        for a in alerts:
            print(f"  ALERT {a['symbol']}: ${a['price']:.4f} ({a['change_pct']:+.2f}%)")
        if args.once:
            return 0
        time.sleep(max(10, args.interval))


if __name__ == "__main__":
    raise SystemExit(main())
