# 🛰️ Solana Exit Radar

**Before you buy a Solana token, check whether you can actually sell it.**

Most token tools tell you the price. Exit Radar answers the question that
matters when things go wrong: *at my position size, what would I actually
receive if I sold right now — and what could block my exit entirely?*

Enter a Solana token mint address and a position size in USD. The app pulls
live onchain data from the CoinGecko API, estimates price impact for your
exit, checks the red flags that trap sellers (freeze authority, honeypot,
thin liquidity, concentrated holders), and returns a transparent
**Buy / Watch / Avoid** verdict with every reason spelled out.

Paper-only by design: no wallet connection, no signing, no funds. It never
asks for a private key.

Built for the **CoinGecko × Superteam “Long Tail” hackathon**,
Trading & Financial Markets track.

**Live demo:** https://solana-exit-radar.vercel.app

## Screenshots

Live captures (12 Dec 2026, CoinGecko Analyst data — numbers move with the
market, so re-running the same check will show slightly different figures):

| BONK, $1,000 exit → Buy | JUP, $10,000 exit → Watch (holder concentration) |
|---|---|
| ![BONK Buy verdict](docs/screenshots/01-verdict.png) | ![JUP Watch verdict and exit estimate](docs/screenshots/02-exit-estimate.png) |

| Thin new token (Koji), $2,500 exit → Avoid | Same BONK, $50,000 exit → Avoid (size matters) |
|---|---|
| ![Koji Avoid verdict](docs/screenshots/03-avoid-thin.png) | ![BONK Avoid at larger size](docs/screenshots/04-avoid-size.png) |

## Quick start

Requirements: Python 3.10+ only. No dependencies to install — the backend
uses the standard library (`http.server` + `urllib`), and the frontend is
plain HTML/CSS/JS with a hand-drawn canvas chart.

```bash
git clone <this-repo>
cd coingecko-exit-radar

# Live mode (Analyst plan key):
COINGECKO_API_KEY=your_key_here python3 server.py

# …or demo mode (no key): clearly labelled sample scenarios only
python3 server.py
```

Open http://localhost:8000

Configuration via environment variables (or a local `.env` file — see
[`.env.example`](.env.example); `.env` is git-ignored and must never be
committed):

| Variable | Meaning |
|---|---|
| `COINGECKO_API_KEY` | Your CoinGecko API key. Server-side only; never sent to the browser. |
| `COINGECKO_API_TIER` | `pro` (default, Analyst plan and above) or `demo` for a free demo key. |
| `PORT` | Port to listen on (default `8000`). |
| `HOST` | Interface to bind (default `0.0.0.0`). |

Run the tests (50 unit tests, no network needed):

```bash
python3 -m unittest discover -s tests -v
```

### Deploying the live demo (Vercel)

The demo is deployed on **Vercel** (free tier, no credit card required —
Render was tried first but asked for a card for verification, so Vercel was
chosen instead). The repo is Vercel-ready:

- `api/index.py` — Python serverless function handling every `/api/*`
  route, sharing its routing with `server.py` via `radar/http_api.py`, so
  behaviour (demo labelling, errors, verdicts) is identical.
- `public/` — the static UI, served by Vercel at `/`. (Locally,
  `server.py` serves the same folder.)
- `vercel.json` — rewrites `/api/*` to the function and gives it a 30s
  time limit for the three CoinGecko calls.

To deploy your own copy: import this repo at
[vercel.com/new](https://vercel.com/new), keep the default settings (no
build command, no framework preset), add the environment variables
`COINGECKO_API_KEY` (your key) and `COINGECKO_API_TIER=pro` in the project
settings, and deploy. The key lives only in Vercel's environment settings —
never in the repo, never in the browser.

Any host that runs a Python process also works (Railway/Fly/your own VPS):
a `Procfile` is included (`web: python3 server.py`); set
`COINGECKO_API_KEY` in the host's environment settings.

## How Coingecko API is used

All calls are server-side `GET` requests to
`https://pro-api.coingecko.com/api/v3` with the `x-cg-pro-api-key` header
(Analyst plan). With `COINGECKO_API_TIER=demo` the same endpoints are called
on `https://api.coingecko.com/api/v3` with `x-cg-demo-api-key`. Three calls
per analysis, all scoped to network `solana`:

| Endpoint | What it drives in the UI |
|---|---|
| `GET /onchain/networks/solana/tokens/{address}?include=top_pools` | Token name/symbol, price, market cap, FDV, total liquidity, 24h volume, and the top DEX pools (name, DEX, reserve in USD, 24h volume, creation date) used for the price-impact estimate. |
| `GET /onchain/networks/solana/tokens/{address}/info` | Security & holder checks: mint authority, freeze authority, honeypot flag, holder count, top-10 holder distribution, developer holding %, GT Score. |
| `GET /onchain/networks/solana/tokens/{address}/ohlcv/day?aggregate=1&limit=30` | 30 daily OHLCV candles from the token's most liquid pool, drawn as the price chart. |

Error handling is explicit: HTTP 401/403 → “key rejected, check tier”;
404 → “token not found on Solana”; 429 → “rate limit, retry shortly”.
If the info or OHLCV call fails, the analysis still completes and the
missing fields are shown as **“not reported”** — missing data is never
silently treated as safe.

Data attribution (“Data by CoinGecko”, linked to coingecko.com/en/api) is in
the page footer, and the exact endpoints used are listed under every result.

**Demo mode honesty:** with no API key configured, live lookup is disabled
and the UI offers three sample scenarios. Sample tokens are named
“(SAMPLE)”, use fake addresses, and every result carries a permanent
“SAMPLE DATA” banner. Sample numbers are never presented as live data.

## How Solana is used

The input is a **Solana mint address** (validated as base58, 32–44 chars).
Every CoinGecko call is scoped to the `solana` network, so pools, reserves,
volume, holder distribution, authority flags, and OHLCV all come from
Solana DEX activity (Raydium, Orca, Meteora, PumpSwap, … as returned by the
API). The security checks are Solana-specific: SPL **mint authority**
(supply can be inflated) and **freeze authority** (your token account can
be frozen, blocking any exit) are read from CoinGecko's token-info data.

The app itself is read-only and paper-only: it does not connect a wallet,
build transactions, or sign anything. It models an exit; it does not
execute one.

## How the numbers work

**Price impact (constant-product model).** A pool's `reserve_in_usd` is the
value of both sides; assuming a balanced pool, the quote side you receive
when selling is ≈ `reserve_in_usd / 2` (call it Q). Selling tokens worth S
at spot returns `Q·S/(Q+S)`, so impact = `S/(Q+S)`. The combined figure
sums Q across the top pools (equivalent to splitting the sell in proportion
to depth at a shared spot price). An assumed 0.25% pool fee is applied on
top and reported **separately** from impact. The UI also inverts the model
to show the maximum sell size for ≤2% and ≤5% impact, and the marginal
price move your sell would cause. All assumptions are printed in the UI
under “How this estimate is calculated”.

Known limitation, stated in the UI: concentrated-liquidity pools (Orca
Whirlpools, Raydium CLMM, Meteora DLMM) and bonding curves can differ
materially from a constant-product estimate, in either direction. This is
an estimate, not a swap quote.

**Verdict rules** (every triggered rule prints its reason with the metric):

| Verdict | Triggered by |
|---|---|
| **Avoid** | Honeypot flag; freeze authority active; estimated impact > 15% at your size; total liquidity < $10K. |
| **Watch** | Impact 5–15%; liquidity < $50K; 24h volume below your position; mint authority active; top-10 holders > 50%; developer holding ≥ 10%; < 100 holders; GT Score < 30; oldest pool < 1 day old; impact not estimable. |
| **Buy** | None of the above — exit looks feasible at this size and no major red flags found. |

“Buy” is **not** a price prediction or financial advice; it means the exit
door looks open at the size you entered.

## Project structure

```
server.py            Zero-dependency HTTP server + API proxy (key stays server-side)
api/index.py         Vercel Python serverless entry point (same /api/* routes)
vercel.json          Vercel rewrites (/api/* → function) + function time limit
radar/
  coingecko.py       CoinGecko onchain client (pro/demo tiers, clear errors)
  analyze.py         Validation, payload normalization, orchestration
  http_api.py        Shared JSON API routing for server.py and api/index.py
  impact.py          Constant-product price-impact math + assumptions
  decision.py        Transparent Buy/Watch/Avoid rules with reasons
  demo.py            Clearly labelled SAMPLE scenarios (no key needed)
public/              Single-page UI (HTML/CSS/JS, canvas chart, no libraries);
                     served by Vercel at / and by server.py locally
tests/               50 unit tests: impact math, decision rules, demo/validation,
                     live-payload normalization, Vercel adapter
docs/screenshots/    Submission screenshots
```

## License

MIT. Market data © CoinGecko — see https://www.coingecko.com/en/api for terms.
