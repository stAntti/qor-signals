"""Static page with today's lists. Published from docs/ with GitHub Pages."""
from html import escape
from pathlib import Path

from .scoring import fmt_usd

REPO_URL = "https://github.com/stAntti/qor-signals"
SEG_COLORS = ["#9945FF", "#7B61FF", "#4F8BFF", "#19C3C8", "#14F195", "#7DF5C4"]


def _safe_url(url: str | None) -> str | None:
    if url and (url.startswith("https://") or url.startswith("http://")):
        return url
    return None


def _contacts(s: dict) -> str:
    links = []
    if s.get("twitter"):
        h = escape(str(s["twitter"]).lstrip("@"))
        links.append(f'<a class="pill" href="https://x.com/{h}" rel="nofollow noopener">X @{h}</a>')
    if s.get("telegram"):
        h = escape(str(s["telegram"]).lstrip("@"))
        links.append(f'<a class="pill" href="https://t.me/{h}" rel="nofollow noopener">Telegram</a>')
    site = _safe_url(s.get("website"))
    if site:
        links.append(f'<a class="pill" href="{escape(site)}" rel="nofollow noopener">Website</a>')
    if s.get("pool"):
        links.append(f'<a class="pill ghost" href="https://www.geckoterminal.com/solana/pools/{escape(s["pool"])}" '
                     f'rel="nofollow noopener">Chart</a>')
    return "".join(links) or '<span class="muted">no contacts listed</span>'


def _chips(s: dict) -> str:
    chips = []
    if s.get("volume_h24") is not None:
        chips.append(("24h volume", fmt_usd(s["volume_h24"]), ""))
    if s.get("reserve_usd") is not None:
        chips.append(("Liquidity", fmt_usd(s["reserve_usd"]), ""))
    if s.get("age_hours") is not None:
        a = s["age_hours"]
        chips.append(("Pool age", f"{a:.0f}h" if a >= 1 else f"{a * 60:.0f}m", ""))
    if s.get("buyers_h24") is not None:
        chips.append(("Buyers 24h", f"{s['buyers_h24']:,}", ""))
    if s.get("top10_pct") is not None:
        p = s["top10_pct"]
        chips.append(("Top 10 hold", f"{p:.0f}%", "warn" if p >= 80 else ""))
    if s.get("mint_open") is not None:
        chips.append(("Mint", "open" if s["mint_open"] else "closed", "warn" if s["mint_open"] else "ok"))
    if s.get("freeze_open") is not None:
        chips.append(("Freeze", "open" if s["freeze_open"] else "closed", "warn" if s["freeze_open"] else "ok"))
    return "".join(f'<div class="chip {c}"><span>{escape(k)}</span><b>{escape(v)}</b></div>' for k, v, c in chips)


def _bar(hits: list) -> str:
    segs = "".join(
        f'<i style="width:{max(0, h["points"])}%;background:{SEG_COLORS[n % len(SEG_COLORS)]}" '
        f'title="+{h["points"]}: {escape(h["reason"])}"></i>'
        for n, h in enumerate(hits))
    return f'<div class="bar">{segs}</div>'


def _ring(score: int, size: str = "") -> str:
    return (f'<div class="ring {size}" style="--p:{max(0, min(100, score))}">'
            f'<b>{score}</b><span>/100</span></div>')


def _card(item: dict, rank: int) -> str:
    s = item["signals"]
    reasons = "".join(
        f'<li><span class="pts" style="background:{SEG_COLORS[n % len(SEG_COLORS)]}">+{h["points"]}</span>'
        f'{escape(h["reason"])}</li>' for n, h in enumerate(item["hits"]))
    return f"""
    <article class="card">
      <div class="card-top">
        <span class="rank">#{rank}</span>
        <div class="name"><h3>{escape(str(s.get('name') or s.get('symbol')))}</h3>
          <span class="sym">${escape(str(s.get('symbol') or ''))}</span></div>
        {_ring(item['score'])}
      </div>
      {_bar(item['hits'])}
      <div class="chips">{_chips(s)}</div>
      <ul class="reasons">{reasons}</ul>
      <div class="contacts">{_contacts(s)}</div>
      <details><summary>First message, ready for a person to send ({escape(item.get('draft_source', 'template'))})</summary>
        <pre>{escape(item.get('draft', ''))}</pre></details>
    </article>"""


def _overlap_pairs(result: dict) -> list:
    """(picked_offer, picked_item, stopped_offer, rejected_item) for tokens one seller wants and another drops."""
    offers = result["offers"]
    pairs = []
    for a in offers:
        picked = {i["signals"]["mint"]: i for i in a["top"]}
        for b in offers:
            if a is b:
                continue
            for r in b["rejected"]:
                m = r["signals"]["mint"]
                if m in picked and r.get("stops") and not r["stops"][0].startswith("No website"):
                    pairs.append((a, picked[m], b, r))
    return pairs


def _hero_moment(result: dict) -> str:
    pairs = _overlap_pairs(result)
    if not pairs:
        return ""
    a, item, b, rej = pairs[0]
    s = item["signals"]
    extra = ""
    if len(pairs) > 1:
        extra = "<p class='muted center'>Also today: " + ", ".join(
            f"{escape(str(p[1]['signals'].get('symbol')))}" for p in pairs[1:]) + "</p>"
    return f"""
<section class="moment" id="moment"><div class="wrap">
  <p class="eyebrow">The idea in one token</p>
  <h2>Same token, different answer</h2>
  <p class="sub">Both sellers look at the same on-chain data. Their rules are different, so the agent answers differently.</p>
  <div class="vs">
    <div class="side yes">
      <p class="verdict">Write to them</p>
      <h4>{escape(a['title'])}</h4>
      {_ring(item['score'], 'big')}
      <p>{escape(item['hits'][0]['reason'])}</p>
    </div>
    <div class="token">
      <span class="sym big">${escape(str(s.get('symbol') or ''))}</span>
      <span class="muted">{escape(str(s.get('name') or ''))}</span>
      <div class="chips col">{_chips(s)}</div>
    </div>
    <div class="side no">
      <p class="verdict">Skip it</p>
      <h4>{escape(b['title'])}</h4>
      <div class="stop">STOP</div>
      <p>{escape(rej['stops'][0])}</p>
    </div>
  </div>
  {extra}
</div></section>"""


def _both(result: dict) -> str:
    offers = result["offers"]
    if len(offers) < 2:
        return ""
    sets = [{i["signals"]["mint"]: i["signals"].get("symbol") for i in o["top"]} for o in offers]
    common = set(sets[0]).intersection(*sets[1:])
    if not common:
        return ""
    names = ", ".join(escape(str(sets[0][m])) for m in sorted(common, key=lambda m: str(sets[0][m])))
    return f"<p class='muted center'>On both lists today: <b>{names}</b>. Each seller gets its own reasons and its own message.</p>"


def _rejected(offer: dict) -> str:
    if not offer["rejected"]:
        return ""
    items = "".join(
        f"<li><b>{escape(str(r['signals'].get('symbol')))}</b> {escape(r['stops'][0])}</li>"
        for r in offer["rejected"])
    return (f"<details class='rejected'><summary>Stopped by the rules: {len(offer['rejected'])} tokens</summary>"
            f"<ul>{items}</ul></details>")


def _stats(result: dict) -> str:
    meta = result.get("meta", {})
    leads = sum(len(o["top"]) for o in result["offers"])
    stopped = sum(len(o["rejected"]) for o in result["offers"])
    tiles = [
        (meta.get("candidates"), "new pools pulled from CoinGecko"),
        (result.get("tokens_checked"), "tokens checked on Solana mainnet"),
        (len(result["offers"]), "sellers, each with its own rules"),
        (leads, "leads with reasons and a message"),
        (stopped, "tokens stopped by a rule"),
    ]
    return '<div class="stats">' + "".join(
        f'<div><b>{escape(str(v))}</b><span>{escape(t)}</span></div>' for v, t in tiles if v is not None) + "</div>"


STEPS = [
    ("1", "Find", "CoinGecko onchain API",
     "Pulls fresh Solana pools with the pool megafilter, then token info and recent trades for each one."),
    ("2", "Check", "Solana mainnet RPC",
     "Reads the token mint account: can the team still mint more supply, can it freeze wallets."),
    ("3", "Score", "Rules per seller",
     "Each seller is a YAML file: hard stops and points, each with a plain reason. Score 0 to 100."),
    ("4", "Draft", "Message, not spam",
     "Writes a short first message from the reasons. A person reads it and decides whether to send."),
]


CSS = """
:root{--bg:#07080c;--bg2:#0d0f16;--card:#11141c;--line:#222737;--fg:#eef0f6;--muted:#8a90a3;
--p:#9945FF;--g:#14F195;--warn:#ff7a59;--ok:#14F195}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font:15px/1.55 Inter,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--fg);background:var(--bg)}
a{color:var(--g)}.muted{color:var(--muted)}.center{text-align:center}
.wrap{max-width:1180px;margin:0 auto;padding:0 22px}
.hero{position:relative;overflow:hidden;padding:84px 0 56px;border-bottom:1px solid var(--line)}
.hero:before{content:"";position:absolute;inset:-40% -10% auto;height:620px;
background:radial-gradient(closest-side,rgba(153,69,255,.38),transparent 70%) 18% 40%/60% 100% no-repeat,
radial-gradient(closest-side,rgba(20,241,149,.25),transparent 70%) 85% 30%/55% 90% no-repeat;filter:blur(10px);z-index:0}
.hero>*{position:relative;z-index:1}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;letter-spacing:.02em}
.logo{width:28px;height:28px;border-radius:8px;background:linear-gradient(135deg,var(--p),var(--g))}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 0}
.badge{border:1px solid var(--line);background:rgba(255,255,255,.04);border-radius:999px;padding:5px 12px;font-size:13px;color:#c9cdda}
.badge .dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--g);margin-right:7px;box-shadow:0 0 10px var(--g)}
h1{font-size:clamp(34px,5.4vw,64px);line-height:1.05;margin:26px 0 18px;letter-spacing:-.02em;max-width:900px}
h1 em{font-style:normal;background:linear-gradient(90deg,var(--p),var(--g));-webkit-background-clip:text;background-clip:text;color:transparent}
.lead{font-size:19px;color:#c3c7d4;max-width:760px;margin:0}
.cta{display:flex;gap:12px;flex-wrap:wrap;margin-top:28px}
.btn{display:inline-block;padding:11px 18px;border-radius:10px;font-weight:600;text-decoration:none;color:#06110c;background:linear-gradient(90deg,var(--g),#7df5c4)}
.btn.alt{background:transparent;color:var(--fg);border:1px solid var(--line)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:44px}
.stats div{background:rgba(17,20,28,.75);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.stats b{display:block;font-size:34px;line-height:1.1;background:linear-gradient(90deg,#fff,#b9c0d6);-webkit-background-clip:text;background-clip:text;color:transparent}
.stats span{color:var(--muted);font-size:13px}
section{padding:64px 0}
.eyebrow{color:var(--g);text-transform:uppercase;letter-spacing:.14em;font-size:12px;font-weight:700;margin:0 0 8px;text-align:center}
h2{font-size:clamp(26px,3.4vw,38px);margin:0 0 10px;text-align:center;letter-spacing:-.01em}
.sub{color:var(--muted);text-align:center;max-width:680px;margin:0 auto 34px}
.moment{background:linear-gradient(180deg,var(--bg),var(--bg2));border-bottom:1px solid var(--line)}
.vs{display:grid;grid-template-columns:1fr 300px 1fr;gap:18px;align-items:stretch}
.side{border-radius:18px;padding:24px;border:1px solid var(--line);background:var(--card);text-align:center}
.side h4{margin:4px 0 14px;font-size:20px}.side p{color:#c3c7d4;margin:14px 0 0}
.side.yes{border-color:rgba(20,241,149,.45);box-shadow:0 0 40px rgba(20,241,149,.08) inset}
.side.no{border-color:rgba(255,122,89,.45);box-shadow:0 0 40px rgba(255,122,89,.08) inset}
.verdict{font-weight:700;text-transform:uppercase;letter-spacing:.12em;font-size:12px;margin:0!important}
.yes .verdict{color:var(--g)}.no .verdict{color:var(--warn)}
.stop{width:112px;height:112px;margin:0 auto;border-radius:50%;display:grid;place-items:center;font-weight:800;font-size:22px;
letter-spacing:.08em;color:var(--warn);border:3px solid var(--warn);box-shadow:0 0 30px rgba(255,122,89,.25)}
.token{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;padding:10px}
.sym{font-family:ui-monospace,Menlo,Consolas,monospace;color:var(--muted);font-size:13px}
.sym.big{font-size:30px;font-weight:700;color:var(--fg)}
.ring{--p:0;width:58px;height:58px;border-radius:50%;flex:none;display:grid;place-content:center;text-align:center;line-height:1;
background:radial-gradient(closest-side,var(--card) 76%,transparent 78% 100%),conic-gradient(var(--g) calc(var(--p)*1%),#252a3a 0)}
.ring b{font-size:18px}.ring span{font-size:9px;color:var(--muted)}
.ring.big{width:112px;height:112px;margin:0 auto}.ring.big b{font-size:34px}.ring.big span{font-size:12px}
.steps{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;counter-reset:s}
.step{position:relative;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px}
.step .n{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;font-weight:700;background:linear-gradient(135deg,var(--p),var(--g));color:#06110c}
.step h3{margin:14px 0 2px;font-size:18px}.step .src{color:var(--g);font-size:13px;margin:0 0 8px}
.step p{margin:0;color:#b8bdcc;font-size:14px}
.step:not(:last-child):after{content:"→";position:absolute;right:-13px;top:44%;color:var(--muted);font-size:18px}
.sellers{display:grid;grid-template-columns:1fr 1fr;gap:26px}
.seller-head{display:flex;align-items:baseline;justify-content:space-between;gap:10px;border-bottom:1px solid var(--line);padding-bottom:10px;margin-bottom:16px}
.seller-head h3{margin:0;font-size:22px}.seller-head p{margin:0;color:var(--muted);font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px;margin-bottom:14px;transition:border-color .2s}
.card:hover{border-color:#39405a}
.card-top{display:flex;align-items:center;gap:12px}.rank{color:var(--muted);font-weight:700;font-size:14px;width:26px}
.name{flex:1;min-width:0}.name h3{margin:0;font-size:17px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar{display:flex;height:8px;border-radius:99px;background:#1c2030;overflow:hidden;margin:14px 0 12px}
.bar i{display:block;height:100%}
.chips{display:flex;flex-wrap:wrap;gap:6px}.chips.col{justify-content:center;margin-top:10px}
.chip{border:1px solid var(--line);border-radius:8px;padding:4px 8px;font-size:12px;background:#0b0d13}
.chip span{color:var(--muted);margin-right:6px}.chip.warn b{color:var(--warn)}.chip.ok b{color:var(--ok)}
.reasons{list-style:none;padding:0;margin:14px 0 12px}
.reasons li{display:flex;gap:10px;align-items:flex-start;margin:7px 0;font-size:14px;color:#d3d6e0}
.pts{flex:none;font-size:11px;font-weight:700;color:#06110c;border-radius:6px;padding:2px 6px;margin-top:2px}
.contacts{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}
.pill{font-size:12px;text-decoration:none;border:1px solid rgba(20,241,149,.35);border-radius:999px;padding:3px 10px}
.pill.ghost{border-color:var(--line);color:var(--muted)}
details summary{cursor:pointer;color:var(--muted);font-size:13px}
pre{white-space:pre-wrap;font:13px/1.5 ui-monospace,Menlo,Consolas,monospace;background:#0a0c12;border:1px solid var(--line);border-radius:10px;padding:12px;color:#d3d6e0}
.rejected{margin-top:6px}.rejected ul{font-size:13px;color:var(--muted);padding-left:18px}.rejected b{color:var(--warn);margin-right:4px}
.uses{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.use{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:22px}
.use h3{margin:0 0 10px}.use ul{margin:0;padding-left:18px;color:#c3c7d4}
.use code{font-size:12.5px;color:#c9b6ff}
.sample{background:#3a2a00;color:#ffd77a;border-radius:8px;padding:8px 12px;margin-bottom:18px}
footer{border-top:1px solid var(--line);padding:30px 0 50px;color:var(--muted);font-size:13px}
@media (max-width:980px){.vs{grid-template-columns:1fr}.steps{grid-template-columns:1fr 1fr}.step:after{display:none}
.sellers,.uses{grid-template-columns:1fr}}
@media (max-width:560px){.steps{grid-template-columns:1fr}.hero{padding-top:56px}}
"""


def render_page(result: dict) -> str:
    meta = result.get("meta", {})
    sample = "sample" in str(meta.get("source", ""))
    banner = ("<p class='sample'>Sample data from the test fixture, not a live run.</p>" if sample else "")
    when = escape(result["generated_at"].replace("T", " ").replace("Z", " UTC"))
    sellers = []
    for offer in result["offers"]:
        cards = "".join(_card(i, n) for n, i in enumerate(offer["top"], 1)) or "<p class='muted'>Nobody worth writing to today.</p>"
        sellers.append(f"<div><div class='seller-head'><h3>{escape(offer['title'])}</h3>"
                       f"<p>{escape(offer['seller'])}</p></div>{cards}{_rejected(offer)}</div>")
    steps = "".join(
        f'<div class="step"><div class="n">{n}</div><h3>{escape(t)}</h3><p class="src">{escape(src)}</p>'
        f'<p>{escape(d)}</p></div>' for n, t, src, d in STEPS)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>QOR Signals: who to write to today, and why</title>
<meta name="description" content="An agent that reads fresh Solana tokens from CoinGecko and tells each seller who to write to today, why, and what to say.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<header class="hero"><div class="wrap">
{banner}
<div class="brand"><span class="logo"></span>QOR Signals</div>
<h1>Who to write to today, <em>and why.</em></h1>
<p class="lead">An agent for people who sell to new Solana projects. Every day it reads fresh tokens from CoinGecko,
checks them on Solana, and gives each seller a short list: a score, the reasons, the contacts and a first message.
A person decides whether to send it.</p>
<div class="badges">
<span class="badge"><span class="dot"></span>Live run · {when}</span>
<span class="badge">Data provided by CoinGecko</span>
<span class="badge">Solana mainnet</span>
<span class="badge">Runs daily on GitHub Actions</span>
</div>
<div class="cta"><a class="btn" href="#leads">See today's leads</a><a class="btn alt" href="{REPO_URL}">Code on GitHub</a></div>
{_stats(result)}
</div></header>
{_hero_moment(result)}
<section id="how"><div class="wrap">
<p class="eyebrow">How it works</p><h2>From a new pool to a message in four steps</h2>
<p class="sub">No model guesses the numbers. Every reason on this page comes from a value the APIs returned in this run.</p>
<div class="steps">{steps}</div>
</div></section>
<section id="leads" class="moment"><div class="wrap">
<p class="eyebrow">Today's leads</p><h2>Two sellers, two short lists</h2>
<p class="sub">The coloured bar shows where each score comes from. Hover a segment or read the reasons below it.</p>
{_both(result)}
<div class="sellers">{''.join(sellers)}</div>
</div></section>
<section id="stack"><div class="wrap">
<p class="eyebrow">Under the hood</p><h2>What each source gives the agent</h2>
<div class="uses" style="margin-top:28px">
<div class="use"><h3>CoinGecko API</h3><ul>
<li><code>/onchain/pools/megafilter</code> finds fresh Solana pools with volume, falling back to <code>new_pools</code></li>
<li><code>/onchain/networks/solana/tokens/&#123;address&#125;/info</code> gives the website, X, Telegram, holders and top 10 share</li>
<li><code>/onchain/networks/solana/pools/&#123;address&#125;/trades</code> shows recent buyers and the largest trade</li>
<li>{escape(str(meta.get('coingecko_calls', '')))} calls in this run</li></ul></div>
<div class="use"><h3>Solana</h3><ul>
<li><code>getAccountInfo</code> on each token mint over mainnet RPC</li>
<li>Mint authority: can the team still create more tokens</li>
<li>Freeze authority: can the team freeze holders' wallets</li>
<li>{escape(str(meta.get('solana_rpc_calls', '')))} calls in this run</li></ul></div>
</div></div></section>
<footer><div class="wrap">
<p>Data provided by <a href="https://www.coingecko.com/en/api">CoinGecko</a>. Mint and freeze authority read from Solana mainnet RPC.
Contacts are the ones listed on CoinGecko and are not verified. Not financial advice.</p>
<p>Source: {escape(str(meta.get('source', '')))} · <a href="{REPO_URL}">code on GitHub</a> ·
<a href="data/latest.json">today's data as JSON</a></p>
</div></footer></body></html>"""


def write_page(result: dict, docs_dir: Path) -> Path:
    docs_dir.mkdir(parents=True, exist_ok=True)
    out = docs_dir / "index.html"
    out.write_text(render_page(result), encoding="utf-8")
    return out
