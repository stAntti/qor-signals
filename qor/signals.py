"""Turn raw CoinGecko and Solana data into flat signals for one project."""
from datetime import datetime, timezone

CLOSED = {None, "", "no", "false", "none", "null", "renounced"}


def _authority_open(value) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in CLOSED


def _age_hours(created_at: str | None, now: datetime) -> float | None:
    if not created_at:
        return None
    try:
        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    return round((now - dt).total_seconds() / 3600, 1)


def _handle(v):
    """'name/status/123' or '@name' -> 'name'."""
    if not v:
        return None
    h = str(v).strip().lstrip("@").split("/")[0].split("?")[0]
    return h or None


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def build_signals(pool: dict, info: dict | None, trades: list | None,
                  mint: dict | None, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    a = ((info or {}).get("data") or {}).get("attributes") or {}
    tx24 = (pool.get("transactions") or {}).get("h24") or {}
    vol = pool.get("volume_usd") or {}
    pc = pool.get("price_change") or {}
    reserve = pool.get("reserve_usd") or 0
    vol24 = vol.get("h24") or 0
    vol1 = vol.get("h1") or 0
    holders = a.get("holders") or {}
    dist = holders.get("distribution_percentage") or {}
    websites = [w for w in (a.get("websites") or []) if w]
    twitter = _handle(a.get("twitter_handle"))
    telegram = _handle(a.get("telegram_handle"))
    discord = a.get("discord_url") or None

    # Mint and freeze authority: Solana RPC is the source of truth, CoinGecko the fallback.
    if mint is not None:
        mint_open = mint.get("mint_authority") is not None
        freeze_open = mint.get("freeze_authority") is not None
        authority_source = "solana_rpc"
    else:
        mint_open = _authority_open(a.get("mint_authority"))
        freeze_open = _authority_open(a.get("freeze_authority"))
        authority_source = "coingecko" if a else None

    s = {
        "symbol": pool.get("symbol"),
        "name": pool.get("name"),
        "mint": pool.get("mint"),
        "pool": pool.get("pool"),
        "dex": pool.get("dex"),
        "coingecko_coin_id": pool.get("coingecko_coin_id") or a.get("coingecko_coin_id"),
        "listed_on_coingecko": bool(pool.get("coingecko_coin_id") or a.get("coingecko_coin_id")),
        "age_hours": _age_hours(pool.get("pool_created_at"), now),
        "reserve_usd": round(reserve),
        "volume_h24": round(vol24),
        "volume_h1": round(vol1),
        "vol_to_liq": round(vol24 / reserve, 1) if reserve else None,
        "volume_pace": round(vol1 * 24 / vol24, 2) if vol24 else None,
        "price_change_h1": _num(pc.get("h1")),
        "price_change_h24": _num(pc.get("h24")),
        "buys_h24": tx24.get("buys"),
        "sells_h24": tx24.get("sells"),
        "buyers_h24": tx24.get("buyers"),
        "sellers_h24": tx24.get("sellers"),
        "fdv_usd": round(pool["fdv_usd"]) if pool.get("fdv_usd") else None,
        "holders_count": holders.get("count"),
        "top10_pct": _num(dist.get("top_10")),
        "gt_score": round(_num(a.get("gt_score")), 1) if _num(a.get("gt_score")) is not None else None,
        "website": websites[0] if websites else None,
        "twitter": twitter,
        "telegram": telegram,
        "discord": discord,
        "has_contact": bool(websites or twitter or telegram or discord),
        "mint_open": mint_open,
        "freeze_open": freeze_open,
        "authority_source": authority_source,
        "supply": mint.get("supply") if mint else None,
        "token_program": mint.get("program") if mint else None,
        "same_ticker_tokens": pool.get("same_ticker_tokens", 0),
    }
    s.update(_trade_signals(trades or []))
    return s


def _trade_signals(trades: list) -> dict:
    if not trades:
        return {"recent_trades": 0, "recent_buy_share": None, "largest_trade_usd": None,
                "recent_traders": 0}
    buys = 0
    largest = 0.0
    wallets = set()
    for t in trades:
        a = t.get("attributes", t)
        if a.get("kind") == "buy":
            buys += 1
        largest = max(largest, _num(a.get("volume_in_usd")) or 0)
        if a.get("tx_from_address"):
            wallets.add(a["tx_from_address"])
    return {
        "recent_trades": len(trades),
        "recent_buy_share": round(100 * buys / len(trades)),
        "largest_trade_usd": round(largest),
        "recent_traders": len(wallets),
    }
