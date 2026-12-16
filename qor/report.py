"""Generate the public QOR Signals page from one run.

Styles and scripts live in qor/page/ and are inlined into docs/index.html.
"""
import json
import re
from html import escape
from pathlib import Path

from .scoring import fmt_usd

REPO_URL = "https://github.com/stAntti/qor-signals"
SITE_URL = "https://stantti.github.io/qor-signals/"
HERE = Path(__file__).parent


def _t(value, fallback: str = "") -> str:
    return escape(str(value if value is not None else fallback))


def _safe_url(url) -> str | None:
    return url if url and str(url).startswith(("https://", "http://")) else None


def _symbol(signals: dict) -> str:
    return str(signals.get("symbol") or signals.get("name") or "?")


def _short(signals: dict) -> str:
    return _symbol(signals)[:14]


def _title(offer: dict) -> str:
    return str(offer.get("title") or offer.get("id") or "Seller")


def _int(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _first(items, fallback: str) -> str:
    return str(items[0]) if items else fallback


def _switch(offers: list) -> str:
    if len(offers) < 2:
        return ""
    buttons = "".join(
        f'<button type="button" data-seller="{n}" aria-pressed="{"true" if n == 0 else "false"}">{_t(_title(o))}</button>'
        for n, o in enumerate(offers))
    return f'<div class="switch" role="group" aria-label="What you sell"><span>I sell</span>{buttons}</div>'


def _tokens(offers: list) -> list:
    """Every named token of the run with its verdict from each seller."""
    tokens = {}
    for n, offer in enumerate(offers):
        for k, item in enumerate(offer.get("top") or []):
            signals = item.get("signals") or {}
            hits = item.get("hits") or []
            key = signals.get("mint") or f"{n}-{k}"
            tokens.setdefault(key, (_short(signals), {}))[1][n] = {
                "k": "lead", "n": k, "p": _int(item.get("score")),
                "r": str(hits[0].get("reason") or "") if hits else ""}
        for k, item in enumerate(offer.get("rejected") or []):
            signals = item.get("signals") or {}
            key = signals.get("mint") or f"r{n}-{k}"
            tokens.setdefault(key, (_short(signals), {}))[1][n] = {
                "k": "stop", "r": _first(item.get("stops"), "No reason given.")}
    return [(symbol, [by.get(n, {"k": "rest"}) for n in range(len(offers))])
            for symbol, by in tokens.values()]


def _pile(tokens: list, pools: int) -> str:
    """Tags are the named tokens, plain dots are the rest of today's pools."""
    tags = "".join(
        f'<button type="button" class="tag {by[0]["k"]}" data-symbol="{_t(symbol)}" '
        f'data-by="{escape(json.dumps(by))}">{_t(symbol)}<i>{_t(by[0].get("p"))}</i></button>'
        for symbol, by in tokens)
    dots = '<span class="dot" aria-hidden="true"></span>' * max(0, min(pools, 90) - len(tokens))
    return f'<div class="pile">{dots}{tags}</div>'


def _idle_line(tokens: list, pools, checked) -> str:
    line = f"{_t(pools)} new pools came in, {_t(checked)} tokens were checked." if pools and checked else ""
    split = next((s for s, by in tokens if {"lead", "stop"} <= {v["k"] for v in by}), None)
    if split:
        line += f" Switch what you sell and watch <b>{_t(split)}</b>: one seller should write, the other should not."
    return line or "Pick a token to see why it is here."


def _facts(s: dict) -> str:
    def num(key, fmt):
        value = s.get(key)
        if value is None:
            return None
        try:
            return fmt(value)
        except (TypeError, ValueError):
            return str(value)
    rows = [
        ("Pool age", num("age_hours", lambda v: f"{v:.0f}h" if v >= 1 else f"{v * 60:.0f}m")),
        ("24h volume", num("volume_h24", fmt_usd)),
        ("Liquidity", num("reserve_usd", fmt_usd)),
        ("Buyers, 24h", num("buyers_h24", lambda v: f"{v:,}")),
        ("Top 10 hold", num("top10_pct", lambda v: f"{v:.0f}%")),
        ("Mint authority", num("mint_open", lambda v: "Open" if v else "Revoked")),
        ("Freeze authority", num("freeze_open", lambda v: "Open" if v else "Revoked")),
    ]
    return "".join(f'<div class="fact"><dt>{a}</dt><dd>{_t(b)}</dd></div>' for a, b in rows if b is not None)


def _links(s: dict) -> str:
    links = []
    if s.get("twitter"):
        links.append(("X", "https://x.com/" + str(s["twitter"]).lstrip("@")))
    if s.get("telegram"):
        links.append(("Telegram", "https://t.me/" + str(s["telegram"]).lstrip("@")))
    if _safe_url(s.get("website")):
        links.append(("Website", s["website"]))
    if s.get("mint"):
        links.append(("Solscan", f"https://solscan.io/token/{s['mint']}"))
    if s.get("pool"):
        links.append(("Pool chart", f"https://www.geckoterminal.com/solana/pools/{s['pool']}"))
    return "".join(f'<a href="{escape(url)}" rel="nofollow noopener">{label}</a>' for label, url in links)


def _row(item: dict, lead_id: str) -> str:
    s = item.get("signals") or {}
    name = s.get("name") or _symbol(s)
    hits = item.get("hits") or []
    score = _int(item.get("score"))
    why = "".join(f'<li><b>+{_t(h.get("points", 0))}</b><span>{_t(h.get("reason"))}</span></li>' for h in hits)
    return f"""
<div class="row">
  <button class="pick" type="button" aria-expanded="true" aria-controls="{lead_id}">
    <strong>{_t(name)}</strong><em>{score}</em><span>{_t(hits[0].get("reason") if hits else "")}</span></button>
  <article class="card" id="{lead_id}">
    <div class="card-head"><div><h3 class="big">{_t(name)}</h3><p class="sym">${_t(_symbol(s))}</p></div>
      <b class="big score" aria-label="{score} points out of 100">{score}</b></div>
    <ul class="why">{why}</ul>
    <dl class="facts">{_facts(s)}</dl>
    <div class="links">{_links(s)}</div>
    <div class="draft"><pre>{_t(item.get("draft"))}</pre><button type="button">Copy message</button></div>
  </article>
</div>"""


def _panel(offer: dict, n: int, switch: str) -> str:
    top = offer.get("top") or []
    about = _title(offer).lower()
    if top:
        head = f"{len(top)} {'lead' if len(top) == 1 else 'leads'} for {about}"
        rows = "".join(_row(item, f"lead-{n}-{k}") for k, item in enumerate(top))
        body = f'<div class="board"><div>{rows}</div><div class="stage"></div></div>'
    else:
        head, body = f"No leads for {about} today", '<p class="empty">No token passed this rule file.</p>'
    stops = "".join(
        f'<li><span class="tag stop">{_t(_short(r.get("signals") or {}))}</span>'
        f'<span>{_t(_first(r.get("stops"), "No reason given."))}</span></li>'
        for r in offer.get("rejected") or [])
    stopped = f'<div class="no"><h3 class="big">Do not write to</h3><ul>{stops}</ul></div>' if stops else ""
    return f"""
<div class="panel"><h2 class="big">{_t(head)}</h2>
<div class="leads-head"><p>Points show how well a project fits the seller’s rules. They are not a safety rating.
Read the message, change what you want and send it yourself.</p>{switch}</div>
{body}{stopped}</div>"""


def _rule_file() -> str:
    try:
        lines = (HERE / "offers" / "market_maker.yaml").read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    start = next((i for i, line in enumerate(lines) if line.startswith("# A stop")), 0)
    out = []
    for line in lines[start:start + 17]:
        key = re.match(r"^(\s*(?:- )?)([a-z_0-9]+:)(.*)$", line)
        if line.lstrip().startswith("#"):
            out.append(f"<i>{_t(line)}</i>")
        elif key:
            out.append(f"{_t(key[1])}<b>{_t(key[2])}</b>{_t(key[3])}")
        else:
            out.append(_t(line))
    return '<pre aria-label="Part of market_maker.yaml">' + "\n".join(out) + "</pre>"


def _data_table(meta: dict, pools, checked) -> str:
    rows = [
        (pools, "fresh Solana pools found", "CoinGecko <code>/onchain/pools/megafilter</code>"),
        (checked, "tokens looked up: holders, contacts, recent trades",
         "CoinGecko <code>/onchain/networks/solana/tokens/{address}/info</code> and "
         "<code>/onchain/networks/solana/pools/{address}/trades</code>"),
        (meta.get("solana_rpc_calls"), "calls to Solana: can anyone still mint or freeze the token",
         "Solana mainnet RPC <code>getAccountInfo</code>"),
        (meta.get("coingecko_calls"), "CoinGecko API calls for the whole run", "Runs every day at 03:00 UTC"),
    ]
    return "<table>" + "".join(
        f'<tr><td class="big">{_t(n)}</td><td>{what}</td><td>{where}</td></tr>'
        for n, what, where in rows if n is not None) + "</table>"


def render_page(result: dict) -> str:
    result = result or {}
    meta = result.get("meta") or {}
    offers = result.get("offers") or []
    pools, checked = meta.get("candidates"), result.get("tokens_checked")
    when = str(result.get("generated_at") or "").replace("T", " ")[:16]
    when = f"Updated {when} UTC" if when else ""
    sample = "sample" in str(meta.get("source") or "").lower()
    tokens = _tokens(offers)
    switch = _switch(offers)
    panels = "".join(_panel(o, n, switch) for n, o in enumerate(offers))
    css = (HERE / "page" / "page.css").read_text(encoding="utf-8")
    js = (HERE / "page" / "page.js").read_text(encoding="utf-8")
    title = "QOR Signals: who to write to today, and why"
    about = ("A daily list of new Solana projects worth a message, for people who sell to them. "
             "With reasons, contacts and a first draft.")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{about}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{about}">
<meta property="og:type" content="website"><meta property="og:url" content="{SITE_URL}">
<meta property="og:image" content="{SITE_URL}assets/og.jpg"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#4FD07F">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E%3Crect width='40' height='40' rx='9' fill='%234FD07F'/%3E%3Crect x='7' y='13' width='26' height='14' rx='4' fill='%23101A14' transform='rotate(-14 20 20)'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@75..100,400..800&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<script>document.documentElement.className="js"</script>
<style>{css}</style></head><body>
<header class="hero">
  <div class="wrap">
    <div class="top"><b>QOR Signals</b><nav><span class="when">{_t(when)}</span><a href="{REPO_URL}">GitHub</a></nav></div>
    {'<p class="sample">Sample data from a test fixture, not a live run.</p>' if sample else ''}
    <h1 class="big"><span>Who to write to today,</span> <span>and why.</span></h1>
    <div class="pitch"><p>New Solana projects, sorted every day for people who sell to them.</p>{switch}</div>
  </div>
  {_pile(tokens, _int(pools))}
  <div class="say"><div class="wrap"><p aria-live="polite">{_idle_line(tokens, pools, checked)}</p><button type="button" hidden>Open the lead</button></div></div>
</header>
<main>
<section class="leads" id="leads"><div class="wrap">{panels or '<p class="empty">No seller lists in this run.</p>'}</div></section>
<section class="rules"><div class="wrap">
  <div><h2 class="big">Sell something else? Add a file.</h2>
    <p>Each seller is one YAML file: who to skip, what earns points, what the message says. No code to change.</p>
    <p><a href="{REPO_URL}/tree/main/qor/offers">See the rule files</a></p></div>
  {_rule_file()}
</div></section>
<section class="data"><div class="wrap">
  <h2 class="big">What today’s list is made of</h2>
  {_data_table(meta, pools, checked)}
  <p class="fine">Contacts are the ones listed on CoinGecko and are not verified. The check shows whether a mint or freeze authority is open, not who holds it.</p>
</div></section>
</main>
<footer><div class="wrap">
  <a class="big" href="{REPO_URL}">Code on GitHub</a>
  <p>Data provided by <a href="https://www.coingecko.com/en/api">CoinGecko</a>. <a href="data/latest.json">Today’s data as JSON</a>.</p>
  <p>Nothing is sent automatically: a person reads each message and decides. Not financial advice.</p>
</div></footer>
<script src="assets/matter.min.js"></script>
<script>{js}</script>
</body></html>"""


def write_page(result: dict, docs_dir: Path) -> Path:
    docs_dir.mkdir(parents=True, exist_ok=True)
    out = docs_dir / "index.html"
    out.write_text(render_page(result), encoding="utf-8")
    return out
