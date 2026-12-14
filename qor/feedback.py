"""What happened after a human looked at the list. Feeds the next version of the rules."""
import csv
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

OUTCOMES = ("sent", "replied", "meeting", "ignored", "bad_fit")
FILE = Path("data/feedback.csv")


def mark(symbol: str, offer: str, outcome: str, note: str = "") -> None:
    if outcome not in OUTCOMES:
        raise ValueError(f"outcome must be one of {', '.join(OUTCOMES)}")
    FILE.parent.mkdir(parents=True, exist_ok=True)
    new = not FILE.exists()
    with FILE.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["at", "symbol", "offer", "outcome", "note"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), symbol, offer, outcome, note])


def stats() -> dict:
    if not FILE.exists():
        return {}
    with FILE.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out: dict = {}
    for offer in sorted({r["offer"] for r in rows}):
        out[offer] = dict(Counter(r["outcome"] for r in rows if r["offer"] == offer))
    return out
