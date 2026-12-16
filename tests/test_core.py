import json
import unittest
from pathlib import Path

from qor.coingecko import parse_pools
from qor.draft import numbers_in, template_draft
from qor.pipeline import enrich_sample, run
from qor.scoring import load_offer, score
from qor.signals import build_signals
from qor.report import render_page

FIX = Path(__file__).parent / "fixtures" / "sample_run.json"


class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        signals, meta = enrich_sample(FIX)
        cls.result = run(signals, meta)
        cls.by_offer = {o["id"]: o for o in cls.result["offers"]}

    def test_two_offers_give_different_lists(self):
        mm = [i["signals"]["symbol"] for i in self.by_offer["market_maker"]["top"]]
        au = [i["signals"]["symbol"] for i in self.by_offer["audit"]["top"]]
        self.assertTrue(mm and au)
        self.assertNotEqual(mm, au)

    def test_open_mint_is_stop_for_mm_and_reason_for_audit(self):
        mm_top = {i["signals"]["symbol"] for i in self.by_offer["market_maker"]["top"]}
        au_top = {i["signals"]["symbol"] for i in self.by_offer["audit"]["top"]}
        self.assertNotIn("GRVY", mm_top)
        self.assertIn("GRVY", au_top)

    def test_no_contacts_means_stop_everywhere(self):
        for o in self.result["offers"]:
            self.assertNotIn("ORBT", {i["signals"]["symbol"] for i in o["top"]})

    def test_template_draft_has_only_known_numbers(self):
        for o in self.result["offers"]:
            offer = load_offer(o["id"])
            for item in o["top"]:
                facts = " ".join(h.get("say", "") + " " + h["reason"] for h in item["hits"])
                allowed = numbers_in(facts + offer["pitch"] + offer["cta"])
                self.assertEqual(numbers_in(template_draft(item, offer)) - allowed, set())


class TestRules(unittest.TestCase):
    def test_unknown_data_never_triggers(self):
        offer = load_offer("market_maker")
        r = score({"has_contact": True}, offer)
        self.assertFalse(r["stopped"])
        self.assertEqual(r["score"], 0)

    def test_numbers_in(self):
        self.assertEqual(numbers_in("traded $1.2M against $90k, 13.3x"), {"1.2", "90", "13.3"})


class TestParsing(unittest.TestCase):
    def test_parse_pools_json_api_shape(self):
        resp = {
            "data": [{
                "id": "solana_POOL1", "type": "pool",
                "attributes": {"address": "POOL1", "name": "ABC / SOL",
                               "pool_created_at": "2026-12-14T00:00:00Z", "reserve_in_usd": "50000.5",
                               "volume_usd": {"h1": "1000", "h24": "240000"},
                               "price_change_percentage": {"h1": "1.5", "h24": "-20"},
                               "transactions": {"h24": {"buys": 10, "sells": 5, "buyers": 8, "sellers": 4}}},
                "relationships": {"base_token": {"data": {"id": "solana_MINTABC", "type": "token"}},
                                  "dex": {"data": {"id": "raydium", "type": "dex"}}}}],
            "included": [{"id": "solana_MINTABC", "type": "token",
                          "attributes": {"address": "MINTABC", "symbol": "ABC", "name": "Abc"}}],
        }
        pools = parse_pools(resp)
        self.assertEqual(pools[0]["mint"], "MINTABC")
        s = build_signals(pools[0], None, None, None)
        self.assertEqual(s["vol_to_liq"], 4.8)
        self.assertIsNone(s["mint_open"])

    def test_coingecko_authority_fallback(self):
        info = {"data": {"attributes": {"mint_authority": "no", "freeze_authority": "SomeAddr"}}}
        s = build_signals({"mint": "M"}, info, None, None)
        self.assertFalse(s["mint_open"])
        self.assertTrue(s["freeze_open"])


class TestPage(unittest.TestCase):
    def _result(self, **signals):
        base = {"mint": "M1", "symbol": "ABC", "name": "Abc"}
        base.update(signals)
        lead = {"signals": base, "score": 40, "draft": "Hi", "hits": [{"points": 40, "reason": "Fits."}]}
        stop = {"signals": base, "stops": ["Too risky."]}
        return {"generated_at": "2026-12-15T03:00:00Z", "tokens_checked": 1,
                "meta": {"source": "CoinGecko megafilter", "candidates": 3},
                "offers": [{"id": "a", "title": "Audit", "top": [lead], "rejected": []},
                           {"id": "b", "title": "Market making", "top": [], "rejected": [stop]}]}

    def test_page_shows_both_verdicts(self):
        html = render_page(self._result())
        self.assertIn("1 lead for audit", html)
        self.assertIn("No leads for market making today", html)
        self.assertIn("Too risky.", html)
        self.assertIn("Data provided by", html)

    def test_page_escapes_token_data(self):
        html = render_page(self._result(name="<img src=x>", symbol='"><u>', website="javascript:alert(1)"))
        self.assertNotIn("<img src=x>", html)
        self.assertNotIn('"><u>', html)
        self.assertNotIn("javascript:alert", html)

    def test_page_survives_an_empty_run(self):
        self.assertTrue(render_page({}).endswith("</html>"))


if __name__ == "__main__":
    unittest.main()
