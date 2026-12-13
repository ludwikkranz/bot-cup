"""
Bot Cup scoreboard updater.

Runs hourly from GitHub Actions. For each participant it reads their Alpaca
paper keys (ALPACA_KEY_<ID> / ALPACA_SECRET_<ID>, ID upper-cased), takes an
equity snapshot, appends it to data/snapshots/<id>.csv, and rebuilds
data/scoreboard.json for the web page.

Keys come from environment variables, or from SECRETS_JSON (the workflow passes
all repo secrets as one JSON blob, so adding a participant never needs a
workflow edit).

Local test:
    ALPACA_KEY_LUDWIK=... ALPACA_SECRET_LUDWIK=... python scripts/update.py
"""
import csv
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
SNAP_DIR = ROOT / "data" / "snapshots"
OUT = ROOT / "data" / "scoreboard.json"
API = "https://paper-api.alpaca.markets/v2"
FIELDS = ["ts", "equity", "cash", "long_mv", "short_mv", "positions", "account_number"]
PRESEASON_DAYS = 14  # how much history to chart before the start


def utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def secrets() -> dict:
    blob = os.environ.get("SECRETS_JSON")
    found = json.loads(blob) if blob else {}
    found.update({k: v for k, v in os.environ.items() if k.startswith("ALPACA_")})
    return found


def fetch(key: str, secret: str) -> dict:
    h = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}
    acct = requests.get(f"{API}/account", headers=h, timeout=20)
    acct.raise_for_status()
    a = acct.json()
    pos = requests.get(f"{API}/positions", headers=h, timeout=20)
    pos.raise_for_status()
    return {
        "equity": float(a["equity"]),
        "cash": float(a["cash"]),
        "long_mv": float(a.get("long_market_value") or 0),
        "short_mv": float(a.get("short_market_value") or 0),
        "positions": len(pos.json()),
        "account_number": a["account_number"],
        "holdings": sorted(
            ({"symbol": p["symbol"], "mv": float(p["market_value"])} for p in pos.json()),
            key=lambda p: -abs(p["mv"]),
        )[:5],
    }


def count_fills(key: str, secret: str, since: datetime) -> str:
    h = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}
    r = requests.get(
        f"{API}/account/activities/FILL",
        headers=h,
        params={"after": since.isoformat(), "page_size": 100},
        timeout=20,
    )
    if not r.ok:
        return "?"
    n = len(r.json())
    return "100+" if n >= 100 else str(n)


def load_snaps(pid: str) -> list[dict]:
    f = SNAP_DIR / f"{pid}.csv"
    if not f.exists():
        return []
    with f.open() as fh:
        return [
            {**row, "equity": float(row["equity"]), "ts_dt": utc(row["ts"])}
            for row in csv.DictReader(fh)
        ]


def append_snap(pid: str, snap: dict) -> None:
    f = SNAP_DIR / f"{pid}.csv"
    new = not f.exists()
    with f.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow(snap)


def max_drawdown(values: list[float]) -> float:
    peak, worst = float("-inf"), 0.0
    for v in values:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return worst


def main() -> int:
    cfg = json.loads((ROOT / "config.json").read_text())
    people = json.loads((ROOT / "participants.json").read_text())
    start, end = utc(cfg["start"]), utc(cfg["end"])
    base = float(cfg["starting_equity"])
    now = datetime.now(timezone.utc).replace(microsecond=0)
    phase = "pre" if now < start else ("live" if now < end else "final")
    keys = secrets()
    SNAP_DIR.mkdir(parents=True, exist_ok=True)

    board = []
    for p in people:
        pid = p["id"]
        k, s = keys.get(f"ALPACA_KEY_{pid.upper()}"), keys.get(f"ALPACA_SECRET_{pid.upper()}")
        entry = {"id": pid, "name": p["name"], "bot": p.get("bot", ""), "flags": [], "error": None}
        live = None
        if not (k and s):
            entry["error"] = "no keys yet"
        elif phase == "final":
            pass  # competition over: freeze, no new snapshots
        else:
            try:
                live = fetch(k, s)
                append_snap(pid, {"ts": now.isoformat().replace("+00:00", "Z"), **live})
                entry["fills"] = count_fills(k, s, start if phase == "live" else now - timedelta(days=PRESEASON_DAYS))
            except Exception as e:  # keep going for everyone else
                entry["error"] = f"fetch failed: {type(e).__name__}"
                print(f"[{pid}] {e}", file=sys.stderr)

        snaps = load_snaps(pid)
        if phase == "pre":
            window = [r for r in snaps if r["ts_dt"] >= now - timedelta(days=PRESEASON_DAYS)]
        else:
            window = [r for r in snaps if start <= r["ts_dt"] <= end]

        if window:
            last = window[-1]
            entry["equity"] = last["equity"]
            entry["return_pct"] = (last["equity"] / base - 1) * 100
            entry["max_dd_pct"] = max_drawdown([base] + [r["equity"] for r in window]) * 100
            entry["updated"] = last["ts"]
            entry["series"] = [[r["ts"], round(r["equity"], 2)] for r in window]
            if live:
                entry["positions"] = live["positions"]
                entry["holdings"] = live["holdings"]
            # Integrity flags (competition window only)
            if phase != "pre":
                accts = {r["account_number"] for r in window}
                if len(accts) > 1:
                    entry["flags"].append("account changed / reset during competition")
                if abs(window[0]["equity"] - base) > 1 and window[0]["ts_dt"] - start < timedelta(hours=3):
                    entry["flags"].append(f"started with ${window[0]['equity']:,.0f}, not ${base:,.0f}")
        board.append(entry)

    board.sort(key=lambda e: e.get("return_pct", float("-inf")), reverse=True)
    OUT.write_text(json.dumps({
        "generated": now.isoformat().replace("+00:00", "Z"),
        "phase": phase,
        "config": cfg,
        "board": board,
    }, indent=1))
    print(f"phase={phase} participants={len(board)} ok={sum(1 for e in board if not e['error'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
