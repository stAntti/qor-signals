"""On-chain checks straight from Solana RPC.

CoinGecko already reports mint and freeze authority, but they are what a
buyer's decision hangs on, so we read the mint account ourselves as well.
"""
import os

from .http import request_json

DEFAULT_RPC = "https://api.mainnet-beta.solana.com"


class SolanaRPC:
    def __init__(self, url: str | None = None):
        self.url = url or os.environ.get("SOLANA_RPC_URL") or DEFAULT_RPC
        self.calls = 0

    def _call(self, method: str, params: list):
        self.calls += 1
        resp = request_json(self.url, payload={"jsonrpc": "2.0", "id": 1,
                                               "method": method, "params": params})
        if "error" in resp:
            raise RuntimeError(resp["error"].get("message", "rpc error"))
        return resp.get("result")

    def mint_info(self, mint: str) -> dict | None:
        """Return mint/freeze authority, supply and program for a token mint."""
        res = self._call("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
        value = (res or {}).get("value")
        if not value:
            return None
        parsed = (value.get("data") or {}).get("parsed") or {}
        info = parsed.get("info") or {}
        decimals = info.get("decimals") or 0
        supply = info.get("supply")
        return {
            "program": value.get("owner"),
            "mint_authority": info.get("mintAuthority"),
            "freeze_authority": info.get("freezeAuthority"),
            "decimals": decimals,
            "supply": int(supply) / (10 ** decimals) if supply is not None else None,
        }
