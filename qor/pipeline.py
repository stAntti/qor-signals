"""One daily run: collect, enrich, score for every offer, draft, save."""
import json
from datetime import datetime, timezone
from pathlib import Path

from .draft import make_draft
from .scoring import list_offers, load_offer, rank
from .signals import build_signals


def enrich_live(enrich_limit: int = 30, log=print) -> tuple[list[dict], dict]:
    from .coingecko import CoinGecko, collect_candidates
    from .http import HttpError
    from .solana_rpc import SolanaRPC

    cg = CoinGecko()
    rpc = SolanaRPC()
    pools, source = collect_candidates(cg)
    log(f"{len(pools)} candidate tokens from CoinGecko {source}")
    signals = []
    for i, p in enumerate(pools[:enrich_limit], 1):
        info = trades = mint = None
        try:
            info = cg.token_info(p["mint"])
        except HttpError as e:
            log(f"  token info failed for {p['symbol']}: {e}")
        try:
            trades = (cg.pool_trades(p["pool"]) or {}).get("data", [])
        except HttpError as e:
            log(f"  trades failed for {p['symbol']}: {e}")
        try:
            mint = rpc.mint_info(p["mint"])
        except Exception as e:  # noqa: BLE001 - RPC hiccups must not stop the run
            log(f"  Solana RPC failed for {p['symbol']}: {e}")
        signals.append(build_signals(p, info, trades, mint))
        log(f"  [{i}/{min(len(pools), enrich_limit)}] {p['symbol']}")
    meta = {"source": f"CoinGecko {source}", "coingecko_calls": cg.calls,
            "solana_rpc_calls": rpc.calls, "candidates": len(pools)}
    return signals, meta


def enrich_sample(path: Path) -> tuple[list[dict], dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    now = datetime.fromisoformat(raw["as_of"].replace("Z", "+00:00"))
    signals = []
    for c in raw["candidates"]:
        signals.append(build_signals(c["pool"], c.get("info"), c.get("trades"), c.get("mint"), now=now))
    return signals, {"source": "sample fixture (not live data)", "candidates": len(signals),
                     "as_of": raw["as_of"]}


def run(signals: list[dict], meta: dict, offers: list[str] | None = None, top: int = 5) -> dict:
    offers = offers or list_offers()
    result = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "meta": meta, "tokens_checked": len(signals), "offers": []}
    for offer_id in offers:
        offer = load_offer(offer_id)
        ranked = rank(signals, offer, top=top)
        for item in ranked["top"]:
            item["draft"], item["draft_source"] = make_draft(item, offer)
        result["offers"].append({
            "id": offer["id"], "title": offer["title"], "seller": offer["seller"],
            "considered": ranked["considered"],
            "top": ranked["top"],
            "rejected": [{"signals": r["signals"], "stops": r["stops"]} for r in ranked["rejected"]],
        })
    return result


def save(result: dict, data_dir: Path, docs_dir: Path | None = None) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    day = result["generated_at"][:10]
    out = data_dir / f"{day}.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    if docs_dir:
        (docs_dir / "data").mkdir(parents=True, exist_ok=True)
        (docs_dir / "data" / "latest.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return out
