# 01 — Price Monitor Scraper & CSV Pipeline

Pure Python 3 stdlib monitor that pulls live ticker data from Binance REST API, checks 24h volatility against a configurable threshold, prints alerts, and appends clean timestamped rows to CSV.

## Run
```bash
# Live one-shot run
python price_monitor.py --once --threshold 2.0 --out prices_report.csv

# Offline demo mode
python price_monitor.py --once --mock --out demo.csv
```
