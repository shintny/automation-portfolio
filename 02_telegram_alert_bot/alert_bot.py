#!/usr/bin/env python3
"""Telegram Watchlist & Price Alert Bot (Pure Python 3 Stdlib)."""

from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

STATE_FILE = Path("watchlist_state.json")


def tg_call(token: str, method: str, params: dict[str, object] | None = None, timeout: int = 20) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = urllib.parse.urlencode(params or {}).encode("utf-8") if params else None
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_price(symbol: str) -> float:
    url = f"https://api.binance.com/api/v3/ticker/price?symbol={urllib.parse.quote(symbol.upper())}"
    with urllib.request.urlopen(url, timeout=8) as resp:
        return float(json.loads(resp.read().decode("utf-8"))["price"])


def load_watches() -> list[dict[str, object]]:
    if not STATE_FILE.exists():
        return []
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def save_watches(items: list[dict[str, object]]) -> None:
    STATE_FILE.write_text(json.dumps(items, indent=2), encoding="utf-8")


def handle_command(token: str, chat_id: int, text: str, watches: list[dict[str, object]]) -> None:
    parts = text.strip().split()
    cmd = parts[0].lower() if parts else ""
    if cmd in ("/start", "/help"):
        reply = (
            "Price Alert Bot ready.\n"
            "Commands:\n"
            "/ping - check bot status\n"
            "/watch BTCUSDT 95000 - alert when price >= target\n"
            "/list - show active targets"
        )
    elif cmd == "/ping":
        reply = "pong (bot online 24/7)"
    elif cmd == "/watch" and len(parts) == 3:
        sym = parts[1].upper()
        try:
            target = float(parts[2])
            watches.append({"chat_id": chat_id, "symbol": sym, "target": target, "triggered": False})
            save_watches(watches)
            reply = f"Watching {sym} >= ${target:,.4f}"
        except ValueError:
            reply = "Invalid price. Example: /watch BTCUSDT 95000"
    elif cmd == "/list":
        mine = [w for w in watches if w["chat_id"] == chat_id and not w["triggered"]]
        reply = "\n".join(f"- {w['symbol']} >= ${w['target']}" for w in mine) or "No active alerts."
    else:
        reply = "Unknown command. Send /help."
    tg_call(token, "sendMessage", {"chat_id": chat_id, "text": reply})


def check_alerts(token: str, watches: list[dict[str, object]]) -> None:
    changed = False
    for w in watches:
        if w.get("triggered"):
            continue
        try:
            price = fetch_price(str(w["symbol"]))
        except Exception:
            continue
        if price >= float(w["target"]):
            tg_call(
                token,
                "sendMessage",
                {"chat_id": w["chat_id"], "text": f"ALERT: {w['symbol']} hit ${price:,.4f} (target ${w['target']})"},
            )
            w["triggered"] = True
            changed = True
    if changed:
        save_watches(watches)


def main() -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("Set TELEGRAM_BOT_TOKEN env var first. Example: set TELEGRAM_BOT_TOKEN=123:abc")
        return 1

    offset = 0
    watches = load_watches()
    last_check = 0.0
    print("[BOT] Telegram Alert Bot polling started...")
    while True:
        try:
            res = tg_call(token, "getUpdates", {"offset": offset, "timeout": 15}, timeout=20)
            for upd in res.get("result", []):
                offset = max(offset, int(upd["update_id"]) + 1)
                msg = upd.get("message") or {}
                txt = msg.get("text") or ""
                cid = (msg.get("chat") or {}).get("id")
                if cid and txt.startswith("/"):
                    handle_command(token, int(cid), txt, watches)
        except Exception as exc:
            print(f"[WARN] Poll error: {exc}")
            time.sleep(3)

        if time.time() - last_check >= 30:
            last_check = time.time()
            check_alerts(token, watches)


if __name__ == "__main__":
    raise SystemExit(main())
