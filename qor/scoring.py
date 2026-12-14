"""Score a project for one offer using the offer's YAML rules."""
import re
from pathlib import Path

import yaml

OFFERS_DIR = Path(__file__).parent / "offers"


def load_offer(offer_id: str) -> dict:
    path = OFFERS_DIR / f"{offer_id}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"No offer '{offer_id}' in {OFFERS_DIR}")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def list_offers() -> list[str]:
    return sorted(p.stem for p in OFFERS_DIR.glob("*.yaml"))


def _check(cond: dict, s: dict) -> bool:
    v = s.get(cond["field"])
    op = cond["op"]
    if op == "present":
        return bool(v)
    if op == "absent":
        return not v
    if v is None:
        return False  # unknown data never triggers a rule
    target = cond.get("value")
    if op == "eq":
        return v == target
    if op == "ne":
        return v != target
    if op == "gte":
        return v >= target
    if op == "gt":
        return v > target
    if op == "lte":
        return v <= target
    if op == "lt":
        return v < target
    if op == "abs_gte":
        return abs(v) >= target
    raise ValueError(f"Unknown op {op}")


def fmt_usd(v) -> str:
    v = float(v)
    if abs(v) >= 1_000_000:
        return f"${v / 1_000_000:.1f}M"
    if abs(v) >= 1_000:
        return f"${v / 1_000:.0f}k"
    return f"${v:.0f}"


def fmt_value(v, kind: str | None) -> str:
    if kind == "usd":
        return fmt_usd(v)
    if kind == "pct":
        return f"{float(v):.0f}%"
    if kind == "chg":
        v = float(v)
        if abs(v) >= 1000:
            return ">+1000%" if v > 0 else f"{v:+.0f}%"
        return f"{v:+.0f}%"
    if kind == "hours":
        h = float(v)
        if h < 1:
            return "under an hour"
        if h < 1.5:
            return "1 hour"
        return f"{h:.0f} hours" if h < 72 else f"{h / 24:.0f} days"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


_PLACEHOLDER = re.compile(r"\{(\w+)(?::(\w+))?\}")


def render(text: str, s: dict) -> str:
    return _PLACEHOLDER.sub(lambda m: fmt_value(s.get(m.group(1)), m.group(2)), text)


def score(s: dict, offer: dict) -> dict:
    stops = [render(r["reason"], s) for r in offer.get("stops", [])
             if all(_check(c, s) for c in r["when"])]
    hits = []
    for r in offer.get("points", []):
        if all(_check(c, s) for c in r["when"]):
            hit = {"points": r["points"], "reason": render(r["reason"], s)}
            if r.get("say"):
                hit["say"] = render(r["say"], s)
            hits.append(hit)
    hits.sort(key=lambda h: h["points"], reverse=True)
    total = min(100, sum(h["points"] for h in hits))
    return {"score": total, "hits": hits, "stops": stops, "stopped": bool(stops)}


def rank(signals: list[dict], offer: dict, top: int = 5) -> dict:
    scored = []
    for s in signals:
        r = score(s, offer)
        scored.append({"signals": s, **r})
    min_score = offer.get("min_score", 1)
    picked = sorted([x for x in scored if not x["stopped"] and x["score"] >= min_score],
                    key=lambda x: (x["score"], x["signals"].get("volume_h24") or 0), reverse=True)
    rejected = [x for x in scored if x["stopped"]]
    return {"offer": offer, "top": picked[:top], "rejected": rejected,
            "considered": len(scored)}
