"""Static page with today's lists. Published from docs/ with GitHub Pages."""
from html import escape
from pathlib import Path

from .scoring import fmt_usd

REPO_URL = "https://github.com/stAntti/qor-signals"


def _safe_url(url: str | None) -> str | None:
    if url and (url.startswith("https://") or url.startswith("http://")):
        return url
    return None


def _contacts(s: dict) -> str:
    links = []
    if s.get("twitter"):
        h = escape(str(s["twitter"]).lstrip("@"))
        links.append(f'<a href="https://x.com/{h}" rel="nofollow noopener">X @{h}</a>')
    if s.get("telegram"):
        h = escape(str(s["telegram"]).lstrip("@"))
        links.append(f'<a href="https://t.me/{h}" rel="nofollow noopener">Telegram</a>')
    site = _safe_url(s.get("website"))
    if site:
        links.append(f'<a href="{escape(site)}" rel="nofollow noopener">Website</a>')
    return " · ".join(links) or "no contacts listed"


def _facts(s: dict) -> str:
    bits = []
    if s.get("volume_h24") is not None:
        bits.append(f"24h volume {fmt_usd(s['volume_h24'])}")
    if s.get("reserve_usd") is not None:
        bits.append(f"liquidity {fmt_usd(s['reserve_usd'])}")
    if s.get("age_hours") is not None:
        bits.append(f"pool age {s['age_hours']:.0f}h")
    if s.get("mint_open") is not None:
        bits.append("mint open" if s["mint_open"] else "mint closed")
    if s.get("freeze_open") is not None:
        bits.append("freeze open" if s["freeze_open"] else "freeze closed")
    if s.get("same_ticker_tokens"):
        n = s["same_ticker_tokens"]
        bits.append(f"{n} other token{'s' if n > 1 else ''} use{'' if n > 1 else 's'} this ticker")
    if s.get("mint"):
        bits.append(f"mint {s['mint'][:4]}…{s['mint'][-4:]}")
    return " · ".join(bits)


def _card(item: dict, rank: int) -> str:
    s = item["signals"]
    reasons = "".join(f"<li>{escape(h['reason'])}</li>" for h in item["hits"])
    gt = f'<a href="https://www.geckoterminal.com/solana/pools/{escape(s["pool"])}" rel="nofollow noopener">chart</a>' if s.get("pool") else ""
    return f"""
    <article class="card">
      <header>
        <span class="rank">{rank}</span>
        <h3>{escape(str(s.get('name') or s.get('symbol')))} <small>{escape(str(s.get('symbol') or ''))}</small></h3>
        <span class="score" title="score out of 100">{item['score']}</span>
      </header>
      <p class="facts">{escape(_facts(s))} · {gt}</p>
      <ul class="reasons">{reasons}</ul>
      <p class="contacts">{_contacts(s)}</p>
      <details><summary>Draft message ({escape(item.get('draft_source', 'template'))})</summary>
        <pre>{escape(item.get('draft', ''))}</pre></details>
    </article>"""


def _overlap(result: dict) -> str:
    """Tokens that one offer picked and another stopped: the point of the demo."""
    offers = result["offers"]
    rows = []
    for a in offers:
        picked = {i["signals"]["mint"]: i for i in a["top"]}
        for b in offers:
            if a is b:
                continue
            for r in b["rejected"]:
                m = r["signals"]["mint"]
                if m in picked:
                    sym = escape(str(r["signals"].get("symbol")))
                    rows.append(f"<li><b>{sym}</b>: picked for <b>{escape(a['title'])}</b> "
                                f"({escape(picked[m]['hits'][0]['reason'])}) but stopped for "
                                f"<b>{escape(b['title'])}</b> ({escape(r['stops'][0])})</li>")
    if not rows:
        return ""
    return ("<section class='overlap'><h2>Same token, different answer</h2>"
            "<p>The data is the same for both sellers. The rules are not.</p><ul>"
            + "".join(rows) + "</ul></section>")


def _rejected(offer: dict) -> str:
    if not offer["rejected"]:
        return ""
    items = "".join(
        f"<li><b>{escape(str(r['signals'].get('symbol')))}</b>: {escape(r['stops'][0])}</li>"
        for r in offer["rejected"])
    return (f"<details class='rejected'><summary>Not today: {len(offer['rejected'])} "
            f"tokens stopped for {escape(offer['title'].lower())}</summary><ul>{items}</ul></details>")


CSS = """
:root{--fg:#1b1d21;--muted:#62666d;--line:#e3e5e8;--bg:#fafafa;--card:#fff;--accent:#0f6f5c}
@media (prefers-color-scheme:dark){:root{--fg:#e8e9eb;--muted:#9a9ea5;--line:#2c2f34;--bg:#141518;--card:#1b1d21;--accent:#4cc2a5}}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;color:var(--fg);background:var(--bg)}
main{max-width:1180px;margin:0 auto;padding:32px 20px 60px}
h1{font-size:28px;margin:0 0 6px}h2{font-size:19px;margin:28px 0 10px}
.lead{color:var(--muted);margin:0 0 24px;max-width:760px}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:24px}
.col h2{margin-top:0}.col .who{color:var(--muted);margin:-6px 0 12px;font-size:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin-bottom:12px}
.card header{display:flex;align-items:center;gap:10px}.card h3{margin:0;font-size:16px;flex:1}
.card small{color:var(--muted);font-weight:400}.rank{color:var(--muted);font-size:13px;width:14px}
.score{font-weight:600;color:var(--accent);font-size:18px}
.facts{color:var(--muted);font-size:13px;margin:6px 0}.reasons{margin:6px 0 8px;padding-left:18px}
.contacts{font-size:13px;margin:4px 0}a{color:var(--accent)}
details summary{cursor:pointer;color:var(--muted);font-size:13px}
pre{white-space:pre-wrap;font:13px/1.45 ui-monospace,Menlo,Consolas,monospace;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px}
.overlap{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:4px 18px 10px;margin:8px 0 24px}
.rejected{margin:6px 0 0}.rejected ul{font-size:13px;color:var(--muted)}
.sample{background:#fff4d6;color:#6b4e00;border-radius:8px;padding:8px 12px;margin-bottom:18px}
footer{margin-top:36px;color:var(--muted);font-size:13px;border-top:1px solid var(--line);padding-top:14px}
"""


def render_page(result: dict) -> str:
    meta = result.get("meta", {})
    sample = "sample" in str(meta.get("source", ""))
    banner = ("<p class='sample'>Sample data from the test fixture, not a live run.</p>" if sample else "")
    cols = []
    for offer in result["offers"]:
        cards = "".join(_card(i, n) for n, i in enumerate(offer["top"], 1)) or "<p>Nobody worth writing to today.</p>"
        cols.append(f"<section class='col'><h2>{escape(offer['title'])}</h2>"
                    f"<p class='who'>Seller: {escape(offer['seller'])}</p>{cards}{_rejected(offer)}</section>")
    when = escape(result["generated_at"].replace("T", " ").replace("Z", " UTC"))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>QOR Signals: who to write to today</title><style>{CSS}</style></head><body><main>
{banner}
<h1>Who to write to today, and why</h1>
<p class="lead">{result['tokens_checked']} fresh Solana tokens checked on {when}. Each seller gets its own
short list: a score, the reasons behind it, where to reach the team and a first message. A person decides
whether to send it.</p>
{_overlap(result)}
<div class="cols">{''.join(cols)}</div>
<footer>
<p>Data provided by <a href="https://www.coingecko.com/en/api">CoinGecko</a>. Mint and freeze authority
read from Solana mainnet RPC. Contacts are the ones listed on CoinGecko and are not verified.</p>
<p>Source: {escape(str(meta.get('source', '')))} · <a href="{REPO_URL}">code on GitHub</a> ·
<a href="data/latest.json">today's data as JSON</a></p>
</footer></main></body></html>"""


def write_page(result: dict, docs_dir: Path) -> Path:
    docs_dir.mkdir(parents=True, exist_ok=True)
    out = docs_dir / "index.html"
    out.write_text(render_page(result), encoding="utf-8")
    return out
