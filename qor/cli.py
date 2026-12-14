"""qor: command line entry point.

  python -m qor ping                 check the CoinGecko key
  python -m qor run                  live run for every offer, writes docs/index.html
  python -m qor run --sample         same pipeline on the test fixture, no network
  python -m qor offers               list offers and their rules
  python -m qor mark SYMBOL OFFER OUTCOME [--note ...]
  python -m qor stats
"""
import argparse
import sys
from pathlib import Path

from .env import load_dotenv

ROOT = Path.cwd()
SAMPLE = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "sample_run.json"


def _print_result(result: dict) -> None:
    print(f"\n{result['tokens_checked']} tokens checked ({result['meta'].get('source')})")
    for offer in result["offers"]:
        print(f"\n== {offer['title']} ({offer['seller']})")
        for n, item in enumerate(offer["top"], 1):
            s = item["signals"]
            print(f"  {n}. {s['symbol']:<10} {item['score']:>3}  {item['hits'][0]['reason']}")
        print(f"  stopped: {len(offer['rejected'])}")


def main(argv: list[str] | None = None) -> None:
    load_dotenv(str(ROOT / ".env"))
    ap = argparse.ArgumentParser(prog="qor", description="Who to write to today, and why.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ping")
    r = sub.add_parser("run")
    r.add_argument("--sample", action="store_true", help="use the test fixture instead of live data")
    r.add_argument("--top", type=int, default=5)
    r.add_argument("--enrich", type=int, default=30, help="how many candidates to check in depth")
    r.add_argument("--offers", default="", help="comma-separated offer ids (default: all)")
    r.add_argument("--docs", default="docs")
    r.add_argument("--data", default="data/runs")
    sub.add_parser("offers")
    m = sub.add_parser("mark")
    m.add_argument("symbol")
    m.add_argument("offer")
    m.add_argument("outcome")
    m.add_argument("--note", default="")
    sub.add_parser("stats")
    args = ap.parse_args(argv)

    if args.cmd == "ping":
        from .coingecko import CoinGecko
        print(CoinGecko().ping())
        return

    if args.cmd == "offers":
        from .scoring import list_offers, load_offer
        for oid in list_offers():
            o = load_offer(oid)
            print(f"{oid}: {o['title']} | {len(o.get('stops', []))} stops, {len(o.get('points', []))} point rules")
        return

    if args.cmd == "mark":
        from .feedback import mark
        mark(args.symbol, args.offer, args.outcome, args.note)
        print("saved")
        return

    if args.cmd == "stats":
        from .feedback import stats
        for offer, counts in stats().items():
            print(offer, counts)
        return

    from .pipeline import enrich_live, enrich_sample, run, save
    from .report import write_page

    if args.sample:
        signals, meta = enrich_sample(SAMPLE)
    else:
        signals, meta = enrich_live(enrich_limit=args.enrich)
    offers = [o for o in args.offers.split(",") if o] or None
    result = run(signals, meta, offers=offers, top=args.top)
    docs = Path(args.docs)
    if args.sample:
        out = save(result, Path(args.data) / "sample")
    else:
        out = save(result, Path(args.data), docs)
    page = write_page(result, docs if not args.sample else docs / "sample")
    _print_result(result)
    print(f"\nsaved {out} and {page}")


if __name__ == "__main__":
    main(sys.argv[1:])
