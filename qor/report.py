"""Static page with today's lists. Published from docs/ with GitHub Pages."""
from html import escape
from pathlib import Path

from .scoring import fmt_usd

REPO_URL = "https://github.com/stAntti/qor-signals"
SEG_COLORS = ["#47D7E8", "#B7F36B", "#2FA9B8", "#8FD14F", "#9BE9F2", "#D7F7A8"]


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
    if s.get("mint"):
        links.append(f'<a class="pill ghost" href="https://solscan.io/token/{escape(s["mint"])}" rel="nofollow noopener">Mint on Solscan</a>')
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
        chips.append(("Mint authority", "present" if s["mint_open"] else "revoked", "warn" if s["mint_open"] else "ok"))
    if s.get("freeze_open") is not None:
        chips.append(("Freeze authority", "present" if s["freeze_open"] else "revoked", "warn" if s["freeze_open"] else "ok"))
    return "".join(f'<div class="chip {c}"><span>{escape(k)}</span><b>{escape(v)}</b></div>' for k, v, c in chips)


def _bar(hits: list) -> str:
    segs = "".join(
        f'<i style="width:{max(0, h["points"])}%;background:{SEG_COLORS[n % len(SEG_COLORS)]}" '
        f'title="+{h["points"]}: {escape(h["reason"])}"></i>'
        for n, h in enumerate(hits))
    return f'<div class="bar">{segs}</div>'


def _ring(score: int, size: str = "") -> str:
    return (f'<div class="ring {size}" style="--p:{max(0, min(100, score))}">'
            f'<b>{score}</b><span>rule fit</span></div>')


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
      <div class="draft"><p class="draft-label">First message · a person reads it and decides whether to send</p>
        <pre>{escape(item.get('draft', ''))}</pre></div>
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
  <div class="token">
    <span class="sym big">${escape(str(s.get('symbol') or ''))}</span>
    <span class="muted">{escape(str(s.get('name') or ''))}</span>
    <div class="chips col">{_chips(s)}</div>
  </div>
  <div class="vs">
    <div class="side yes">
      <p class="verdict">Write to them</p>
      <h4>{escape(a['title'])}</h4>
      {_ring(item['score'], 'big')}
      <p>{escape(item['hits'][0]['reason'])}</p>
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


def _hero_proof(result: dict) -> str:
    pairs = _overlap_pairs(result)
    if not pairs:
        return ""
    a, item, b, rej = pairs[0]
    sym = escape(str(item["signals"].get("symbol") or ""))
    return (f'<p class="hero-proof"><b>Today\'s example</b> · ${sym}: the {escape(a["title"].lower())} seller gets a lead '
            f'({item["score"]} rule points), the {escape(b["title"].lower())} seller stops: {escape(rej["stops"][0])} '
            f'<a href="#moment">See both</a></p>')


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
    unique_stopped = len({r["signals"]["mint"] for o in result["offers"] for r in o["rejected"]})
    tiles = [
        (meta.get("candidates"), "new pools pulled from CoinGecko"),
        (result.get("tokens_checked"), "tokens checked on Solana mainnet"),
        (len(result["offers"]), "sellers, each with its own rules"),
        (leads, "leads with reasons and a message"),
        (stopped, f"hard stops across sellers · {unique_stopped} unique tokens"),
    ]
    return '<div class="stats">' + "".join(
        f'<div><b>{escape(str(v))}</b><span>{escape(t)}</span></div>' for v, t in tiles if v is not None) + "</div>"


STEPS = [
    ("1", "Find", "CoinGecko onchain API",
     "Pulls fresh Solana pools with the pool megafilter, then token info and recent trades for each one."),
    ("2", "Check", "Solana mainnet RPC",
     "Reads each mint account: is a mint authority or a freeze authority still present. Who holds it is not checked."),
    ("3", "Score", "Rules per seller",
     "Each seller is a YAML file: hard stops and points, each with a plain reason. Score 0 to 100."),
    ("4", "Draft", "Message, not spam",
     "Writes a short first message from the reasons. A person reads it and decides whether to send."),
]


CSS = """
:root{--bg:#0B0F14;--bg2:#0E141B;--card:#141B23;--line:#24303C;--fg:#F2F5F7;--muted:#96A3AF;
--c:#47D7E8;--g:#B7F36B;--warn:#FF6B6B;--ok:#B7F36B;--mono:"IBM Plex Mono",ui-monospace,Menlo,Consolas,monospace}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font:16px/1.55 Inter,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--fg);background:var(--bg);overflow-wrap:break-word}
a{color:var(--c)}.muted{color:var(--muted)}.center{text-align:center}
.wrap{max-width:1180px;margin:0 auto;padding:0 20px}
.hero{position:relative;overflow:hidden;padding:28px 0 56px;border-bottom:1px solid var(--line)}
.hero:before{content:"";position:absolute;right:-180px;top:-220px;width:720px;height:720px;
background:radial-gradient(closest-side,rgba(71,215,232,.16),transparent 70%);z-index:0}
.hero>*{position:relative;z-index:1}
.topbar{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;letter-spacing:.02em}
.logo{width:26px;height:26px;border-radius:7px;border:2px solid var(--c);box-shadow:inset 0 0 0 5px var(--bg),inset 0 0 0 12px var(--c)}
.attr{font:600 13px var(--mono);text-decoration:none;color:var(--fg);border:1px solid var(--line);background:var(--card);border-radius:8px;padding:6px 12px}
.attr:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--g);margin-right:8px}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 0}
.badge{border:1px solid var(--line);background:var(--card);border-radius:8px;padding:5px 11px;font:13px var(--mono);color:var(--muted)}
.badge .dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--g);margin-right:7px;box-shadow:0 0 10px var(--g)}
h1{font-size:clamp(34px,5.4vw,64px);line-height:1.05;margin:56px 0 18px;letter-spacing:-.025em;max-width:900px;font-weight:800}
h1 em{font-style:normal;color:var(--c)}
.hero-proof{margin:20px 0 0;padding:12px 16px;border:1px solid var(--line);border-left:3px solid var(--g);border-radius:10px;background:var(--card);color:#C9D2DA;max-width:760px}
.hero-proof b{color:var(--g)}
.lead{font-size:19px;color:#C9D2DA;max-width:760px;margin:0}
.cta{display:flex;gap:12px;flex-wrap:wrap;margin-top:28px}
.btn{display:inline-block;padding:11px 18px;border-radius:10px;font-weight:700;text-decoration:none;color:#0B0F14;background:var(--c)}
.btn.alt{background:transparent;color:var(--fg);border:1px solid var(--line)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:44px}
.stats div{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px}
.stats b{display:block;font:600 36px/1.1 var(--mono);color:var(--c)}
.stats span{color:var(--muted);font-size:13px}
section{padding:64px 0}
.eyebrow{color:var(--c);text-transform:uppercase;letter-spacing:.14em;font:600 12px var(--mono);margin:0 0 8px;text-align:center}
h2{font-size:clamp(26px,3.4vw,38px);margin:0 0 10px;text-align:center;letter-spacing:-.015em}
.sub{color:var(--muted);text-align:center;max-width:680px;margin:0 auto 34px}
.moment{background:var(--bg2);border-bottom:1px solid var(--line)}
.token{display:flex;flex-direction:column;align-items:center;gap:4px;margin:0 auto 20px}
.vs{display:grid;grid-template-columns:1fr 1fr;gap:18px;align-items:stretch}
.side{border-radius:16px;padding:26px;border:1px solid var(--line);background:var(--card);text-align:center}
.side h4{margin:4px 0 16px;font-size:20px}.side p{color:#C9D2DA;margin:16px 0 0}
.side.yes{border-color:rgba(183,243,107,.55);background:linear-gradient(180deg,rgba(183,243,107,.10),var(--card) 60%)}
.side.no{border-color:rgba(255,107,107,.55);background:linear-gradient(180deg,rgba(255,107,107,.10),var(--card) 60%)}
.verdict{font:600 13px var(--mono);text-transform:uppercase;letter-spacing:.12em;margin:0!important}
.yes .verdict{color:var(--g)}.no .verdict{color:var(--warn)}
.stop{width:112px;height:112px;margin:0 auto;border-radius:50%;display:grid;place-items:center;font:600 22px var(--mono);
letter-spacing:.08em;color:var(--warn);border:3px solid var(--warn)}
.sym{font-family:var(--mono);color:var(--muted);font-size:13px}
.sym.big{font-size:30px;font-weight:600;color:var(--fg)}
.ring{--p:0;width:60px;height:60px;border-radius:50%;flex:none;display:grid;place-content:center;text-align:center;line-height:1;
background:radial-gradient(closest-side,var(--card) 76%,transparent 78% 100%),conic-gradient(var(--g) calc(var(--p)*1%),#26313C 0)}
.ring b{font:600 18px var(--mono)}.ring span{font:9px var(--mono);color:var(--muted)}
.ring.big{width:116px;height:116px;margin:0 auto}.ring.big b{font-size:34px}.ring.big span{font-size:12px}
.steps{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.step{position:relative;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px}
.step .n{width:34px;height:34px;border-radius:9px;display:grid;place-items:center;font:600 15px var(--mono);border:1px solid var(--c);color:var(--c)}
.step h3{margin:14px 0 2px;font-size:18px}.step .src{color:var(--c);font:13px var(--mono);margin:0 0 8px}
.step p{margin:0;color:#BCC7D1;font-size:14px}
.step:not(:last-child):after{content:"→";position:absolute;right:-13px;top:44%;color:var(--muted);font-size:18px}
.sellers{display:grid;grid-template-columns:1fr 1fr;gap:26px}
.sellers>div{min-width:0}
.seller-head{display:flex;align-items:baseline;justify-content:space-between;gap:10px;flex-wrap:wrap;border-bottom:1px solid var(--line);padding-bottom:10px;margin-bottom:16px}
.seller-head h3{margin:0;font-size:22px}.seller-head p{margin:0;color:var(--muted);font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;margin-bottom:14px}
.card-top{display:flex;align-items:center;gap:12px}.rank{color:var(--muted);font:600 14px var(--mono);width:26px}
.name{flex:1;min-width:0}.name h3{margin:0;font-size:17px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar{display:flex;height:8px;border-radius:99px;background:#1E2731;overflow:hidden;margin:14px 0 12px}
.bar i{display:block;height:100%}
.chips{display:flex;flex-wrap:wrap;gap:6px}.chips.col{justify-content:center;margin-top:10px}
.chip{border:1px solid var(--line);border-radius:7px;padding:4px 8px;font:12px var(--mono);background:var(--bg)}
.chip span{color:var(--muted);margin-right:6px}.chip.warn b{color:var(--warn)}.chip.ok b{color:var(--ok)}
.reasons{list-style:none;padding:0;margin:14px 0 12px}
.reasons li{display:flex;gap:10px;align-items:flex-start;margin:7px 0;font-size:14px;color:#D5DDE3}
.pts{flex:none;font:600 12px var(--mono);color:#0B0F14;border-radius:6px;padding:2px 7px;margin-top:1px;min-width:38px;text-align:center}
.contacts{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}
.pill{font-size:12px;text-decoration:none;border:1px solid rgba(71,215,232,.4);border-radius:999px;padding:3px 10px}
.pill.ghost{border-color:var(--line);color:var(--muted)}
.draft{border-top:1px solid var(--line);padding-top:12px}
.draft-label{margin:0 0 8px;color:var(--muted);font:12px var(--mono)}
pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:0;font:14px/1.55 Inter,sans-serif;background:var(--bg);border-left:3px solid var(--g);border-radius:0 10px 10px 0;padding:12px 14px;color:#E3E9EE}
details summary{cursor:pointer;color:var(--muted);font-size:13px}
.rejected{margin-top:6px}.rejected ul{font-size:13px;color:var(--muted);padding-left:18px}.rejected b{color:var(--warn);margin-right:4px;font-family:var(--mono)}
.uses{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.use{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px}
.use h3{margin:0 0 10px}.use ul{margin:0;padding-left:18px;color:#C9D2DA}
.use code{font:12.5px var(--mono);color:var(--c);overflow-wrap:anywhere}
.sample{background:#3a2a00;color:#ffd77a;border-radius:8px;padding:8px 12px;margin-bottom:18px}
footer{border-top:1px solid var(--line);padding:30px 0 50px;color:var(--muted);font-size:13px}
@media (max-width:980px){.steps{grid-template-columns:1fr 1fr}.step:after{display:none}.sellers,.uses{grid-template-columns:1fr}}
@media (max-width:640px){.vs,.steps{grid-template-columns:1fr}h1{margin-top:40px}.lead{font-size:17px}section{padding:48px 0}
.stats{grid-template-columns:1fr 1fr}.stats b{font-size:30px}.card{padding:15px}}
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
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=IBM+Plex+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<header class="hero"><div class="wrap">
{banner}
<div class="topbar"><div class="brand"><span class="logo"></span>QOR Signals</div>
<a class="attr" href="https://www.coingecko.com/en/api" rel="noopener">Data provided by CoinGecko</a></div>
<h1>Who to write to today, <em>and why.</em></h1>
<p class="lead">An agent for people who sell to new Solana projects. Every day it reads fresh tokens from CoinGecko,
checks them on Solana, and gives each seller a short list: a score, the reasons, the contacts and a first message.
A person decides whether to send it.</p>
{_hero_proof(result)}
<div class="badges">
<span class="badge"><span class="dot"></span>Live run · {when}</span>
<span class="badge">Solana mainnet</span>
<span class="badge">Runs daily on GitHub Actions</span>
</div>
<div class="cta"><a class="btn" href="#leads">See today's leads</a><a class="btn alt" href="{REPO_URL}">Code on GitHub</a></div>
{_stats(result)}
</div></header>
{_hero_moment(result)}
<section id="how"><div class="wrap">
<p class="eyebrow">How it works</p><h2>From a new pool to a message in four steps</h2>
<p class="sub">Every number on this page comes from this run: pool and token data from CoinGecko, authorities from Solana RPC. The wording around the numbers is written by rules, and a person reviews each message.</p>
<div class="steps">{steps}</div>
</div></section>
<section id="leads" class="moment"><div class="wrap">
<p class="eyebrow">Today's leads</p><h2>Two sellers, two short lists</h2>
<p class="sub">A score is how well a token fits one seller\'s rules, from 0 to 100. It is not a safety rating. Each bar segment is one reason, listed under it with its points.</p>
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
<li>Mint authority: present means more tokens can still be created</li>
<li>Freeze authority: present means token accounts can be frozen</li>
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
