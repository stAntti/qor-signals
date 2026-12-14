"""CoinGecko on-chain API client (Pro / Analyst plan).

The key is read from the COINGECKO_API_KEY environment variable and sent only
in the x-cg-pro-api-key header. It is never logged or written to disk.
"""
import os
import time
import urllib.parse

from .http import HttpError, request_json

PRO_BASE = "https://pro-api.coingecko.com/api/v3"
NETWORK = "solana"

# Tokens that are quote assets, not projects anyone would sell to.
QUOTE_MINTS = {
    "So11111111111111111111111111111111111111112",   # wSOL
    "EPjFWdd5AufqSSqeM2qJxyxjsU1h4z8tVuCGZLsb2qr7v",  # USDC
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",  # USDT
}
QUOTE_SYMBOLS = {"SOL", "WSOL", "USDC", "USDT", "USD1", "PYUSD"}


class CoinGecko:
    def __init__(self, api_key: str | None = None, min_interval: float = 0.15):
        self.api_key = api_key or os.environ.get("COINGECKO_API_KEY", "")
        if not self.api_key:
            raise RuntimeError("COINGECKO_API_KEY is not set (put it in .env)")
        self.min_interval = min_interval
        self._last = 0.0
        self.calls = 0

    def _get(self, path: str, params: dict | None = None):
        wait = self.min_interval - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        url = PRO_BASE + path
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        self._last = time.time()
        self.calls += 1
        return request_json(url, headers={"x-cg-pro-api-key": self.api_key})

    def ping(self):
        return self._get("/ping")

    # --- candidate sources -------------------------------------------------
    def megafilter(self, page: int = 1, **filters):
        params = {"networks": NETWORK, "page": page, "include": "base_token"}
        params.update(filters)
        return self._get("/onchain/pools/megafilter", params)

    def new_pools(self, page: int = 1):
        return self._get(f"/onchain/networks/{NETWORK}/new_pools",
                         {"page": page, "include": "base_token"})

    # --- enrichment ----------------------------------------------------------
    def token_info(self, mint: str):
        return self._get(f"/onchain/networks/{NETWORK}/tokens/{mint}/info")

    def pool_trades(self, pool: str):
        return self._get(f"/onchain/networks/{NETWORK}/pools/{pool}/trades")


def _included_tokens(resp: dict) -> dict:
    out = {}
    for item in resp.get("included", []) or []:
        if item.get("type") == "token":
            out[item.get("id")] = item.get("attributes", {})
    return out


def parse_pools(resp: dict) -> list[dict]:
    """Flatten a pools response into plain dicts with the base token attached."""
    tokens = _included_tokens(resp)
    pools = []
    for item in resp.get("data", []) or []:
        a = item.get("attributes", {})
        rel = item.get("relationships", {})
        base_id = ((rel.get("base_token") or {}).get("data") or {}).get("id", "")
        base = tokens.get(base_id, {})
        mint = base.get("address") or base_id.split("_", 1)[-1]
        symbol = (base.get("symbol") or "").upper()
        if not mint or mint in QUOTE_MINTS or symbol in QUOTE_SYMBOLS:
            continue
        dex = ((rel.get("dex") or {}).get("data") or {}).get("id", "")
        pools.append({
            "pool": a.get("address"),
            "pool_name": a.get("name"),
            "dex": dex,
            "mint": mint,
            "symbol": base.get("symbol") or (a.get("name") or "?").split(" / ")[0],
            "name": base.get("name") or (a.get("name") or "?").split(" / ")[0],
            "coingecko_coin_id": base.get("coingecko_coin_id"),
            "pool_created_at": a.get("pool_created_at"),
            "reserve_usd": _f(a.get("reserve_in_usd")),
            "fdv_usd": _f(a.get("fdv_usd")),
            "market_cap_usd": _f(a.get("market_cap_usd")),
            "volume_usd": {k: _f(v) for k, v in (a.get("volume_usd") or {}).items()},
            "price_change": {k: _f(v) for k, v in (a.get("price_change_percentage") or {}).items()},
            "transactions": a.get("transactions") or {},
        })
    return pools


def collect_candidates(cg: CoinGecko, max_pools: int = 60, min_reserve: float = 5000,
                       min_volume: float = 10000, max_age_hours: int = 168) -> tuple[list[dict], str]:
    """Fresh Solana pools with real money in them. Megafilter first, new_pools as fallback."""
    pools: list[dict] = []
    source = "megafilter"
    try:
        for page in (1, 2, 3):
            resp = cg.megafilter(page=page, reserve_in_usd_min=int(min_reserve),
                                 h24_volume_usd_min=int(min_volume),
                                 pool_created_hour_max=max_age_hours)
            batch = parse_pools(resp)
            pools.extend(batch)
            if len(batch) < 10 or len(pools) >= max_pools:
                break
    except HttpError:
        pools, source = [], "new_pools"
    if not pools:
        source = "new_pools"
        for page in (1, 2, 3, 4, 5):
            pools.extend(parse_pools(cg.new_pools(page=page)))
        pools = [p for p in pools
                 if (p["reserve_usd"] or 0) >= min_reserve
                 and (p["volume_usd"].get("h24") or 0) >= min_volume]
    # one entry per token: keep its deepest pool
    best: dict[str, dict] = {}
    for p in pools:
        cur = best.get(p["mint"])
        if cur is None or (p["reserve_usd"] or 0) > (cur["reserve_usd"] or 0):
            best[p["mint"]] = p
    # Copycats reuse popular tickers. Keep the deepest token per ticker and remember
    # how many others share it, which is itself worth knowing.
    by_ticker: dict[str, list[dict]] = {}
    for p in best.values():
        by_ticker.setdefault((p["symbol"] or "").upper(), []).append(p)
    unique = []
    for group in by_ticker.values():
        group.sort(key=lambda p: p["reserve_usd"] or 0, reverse=True)
        group[0]["same_ticker_tokens"] = len(group) - 1
        unique.append(group[0])
    ranked = sorted(unique, key=lambda p: p["volume_usd"].get("h24") or 0, reverse=True)
    return ranked[:max_pools], source


def _f(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None
