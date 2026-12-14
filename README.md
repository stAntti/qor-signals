# QOR Signals: who to write to today, and why

Hundreds of tokens launch on Solana every day. If you sell services to crypto projects, as a market maker, an auditor or a growth agency, you can't check them all, and mass outreach burns a small audience fast.

QOR Signals checks fresh Solana tokens every morning with the CoinGecko API and Solana RPC, and gives each seller a short list: who to write to today, why, where to reach the team, and a first message. A person reads it and decides whether to send. Nothing is sent automatically.

**Live page:** https://stantti.github.io/qor-signals/ (updated daily by GitHub Actions)

## The idea in one example

The same token stream is scored for two sellers with different rules:

- **Market maker.** Wants tokens where volume is far larger than pool liquidity, the pool is new, and real wallets are buying. An open mint or freeze authority is a stop: they won't quote a token whose supply can change.
- **Auditor.** Wants tokens with money in them and open authorities, because that is exactly what an audit fixes.

So a token with an open mint authority drops off the market maker's list and goes near the top of the auditor's. The page shows these cases under "Same token, different answer".

## Screenshots

From the live page, run of 14 Dec 2026.

![Hero: who to write to today, with the run's numbers](docs/screenshots/1-hero.jpg)

![Same token, different answer: the auditor picks $STEVE, the market maker stops it](docs/screenshots/2-same-token.jpg)

![Two sellers, two short lists, each lead with its reasons and points](docs/screenshots/3-leads.jpg)

## How it works

```
CoinGecko on-chain API ─┐
                        ├─> signals ─> rules per offer (YAML) ─> score 0-100 + reasons ─> first message ─> a person decides
Solana mainnet RPC ─────┘                                                                                       │
                                                                      feedback: sent / replied / ignored  <──────┘
```

1. **Candidates.** Solana pools from the last 7 days with at least $5k liquidity and $10k daily volume (`megafilter`, with `new_pools` as a fallback). One entry per token, its deepest pool.
2. **Enrichment.** For the top 30 by volume: token info (socials, holders, top-10 share, GT score), recent trades, and the mint account read from Solana RPC.
3. **Scoring.** Each offer is a YAML file in `qor/offers/` with stops and point rules. Every rule that fires becomes a line of the reason, so the score is never a black box. Unknown data never triggers a rule.
4. **Drafts.** By default a template built from the facts that fired. With `ANTHROPIC_API_KEY` set, Claude writes the message instead, and any number in its draft that is not in the collected facts sends it back for a rewrite; after a second miss we fall back to the template.
5. **Feedback.** `python -m qor mark SYMBOL OFFER replied` records what happened, so the rules can be tuned on real replies.

## How CoinGecko API is used

All market and on-chain data comes from the CoinGecko API (Pro base URL, `x-cg-pro-api-key` header).

| Endpoint | Used for |
|---|---|
| `/onchain/pools/megafilter` | Fresh Solana pools filtered by liquidity, 24h volume and pool age |
| `/onchain/networks/solana/new_pools` | Fallback candidate source |
| `/onchain/networks/solana/tokens/{address}/info` | Website, X, Telegram, holder count and top-10 share, GT score, mint and freeze authority |
| `/onchain/networks/solana/pools/{address}/trades` | Recent trades: buy share, largest trade, distinct wallets |

Code: [`qor/coingecko.py`](qor/coingecko.py). The key lives only in `.env` locally or in the `COINGECKO_API_KEY` repository secret, and is never printed or committed.

## How Solana is used

- The whole product is about the Solana ecosystem: Solana tokens and DEX pools as signals, Solana projects as the people to contact.
- For every candidate we read the token's mint account directly from Solana mainnet RPC (`getAccountInfo`, `jsonParsed`) to get mint authority, freeze authority, supply and token program. This is the fact that flips a token between the two lists, so we take it from the chain rather than from a third party. CoinGecko's value is the fallback if RPC fails. Code: [`qor/solana_rpc.py`](qor/solana_rpc.py).

## Run it

```bash
git clone https://github.com/stAntti/qor-signals
cd qor-signals
pip install -r requirements.txt
cp .env.example .env          # put your COINGECKO_API_KEY there
python -m qor ping            # checks the key
python -m qor run             # live run, writes docs/index.html and data/runs/<date>.json
python -m qor run --sample    # same pipeline on the test fixture, no network or key needed
python -m unittest -v
```

Add your own seller by dropping a YAML file into `qor/offers/`; `python -m qor offers` lists them.

Daily runs: `.github/workflows/daily.yml` runs every day at 03:00 UTC (or by hand from the Actions tab), commits the new page to `docs/`, and GitHub Pages serves it.

## What's next

The same loop (signal, reasons, draft, a person decides, feedback) is the core of QOR, a sales tool for B2B companies in Kazakhstan, where the signals are public tenders, company registries and news instead of on-chain data.

## Attribution

Data provided by [CoinGecko](https://www.coingecko.com/en/api). Contacts shown are the ones listed on CoinGecko and are not verified.

## License

MIT
