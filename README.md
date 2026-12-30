# NEXUS: a grounded due-diligence agent for Solana tokens

Give NEXUS a Solana token address and eight agents collect market, liquidity,
holder and security data from the **CoinGecko API**, check it against the
**Solana chain**, test whether the token can actually be sold through
**Jupiter**, argue with each other's findings, give it a 0–100 risk score and
write a short memo. Every figure in the memo cites the evidence it came from,
and a verifier removes any point whose numbers do not match that evidence.

Paste a **wallet address** instead and NEXUS checks every token in it: what it
is worth at CoinGecko prices, what selling it right now would return, and which
holdings are high risk or spam airdrops. Read-only: no wallet connection, no
signature.

A **scout** runs the same investigation on its own over the newest (or
trending) Solana pools and writes a ranked daily brief, optionally to Telegram.

Built for the CoinGecko × Superteam *Long Tail* hackathon, **AI Agents** track.

**Live app: [nexus-solana.streamlit.app](https://nexus-solana.streamlit.app)** ([Türkçe](https://nexus-solana.streamlit.app/?lang=tr)) ·
**Demo video (2 min): [watch](docs/demo/nexus-demo.mp4)** ([Türkçe](docs/demo/nexus-demo-tr.mp4))

<!-- TRACK-RECORD:START -->
### Track record (updated by the scout bot every 6 hours)

Every scout run saves what NEXUS said about each token; about 24 hours later the bot checks the same
tokens again on CoinGecko and Jupiter. Did the tokens it flagged really go bad?

| NEXUS said | Tokens | Lost ≥50% or unsellable | Collapsed / fell / unsellable / held | Median price change (sellable) |
|---|---|---|---|---|
| HIGH or CRITICAL | 858 | **73%** | 138 / 151 / 335 / 234 | -54% |
| LOW or ELEVATED | 190 | **42%** | 40 / 40 / 0 / 110 | -22% |

1048 tokens followed up, 35 waiting; tracking since 2026-12-07, last update 2026-12-30 21:21 UTC. Raw data: [docs/track](docs/track); every call is in the [bot's commit history](https://github.com/se4filod2121-pixel/nexus-ai-agents/commits/main/docs/track/snapshots) before its follow-up. A small sample: read it as a sign, not a statistic.
<!-- TRACK-RECORD:END -->

![Radar: the scout's live screening queue](docs/radar.png)

**Can you get out?** A token minutes old: Jupiter finds no sell route, so the
risk score puts "Cannot be sold" first, each factor tied to its finding id.

![Risk score and exit test on a new token](docs/exit-risk.png)

BONK for contrast: under 1% lost selling $10,000, risk score 0.

![BONK exit test](docs/exit-bonk.png)

![Memo with citations](docs/memo.png)

| Risk and cross-checks | Evidence ledger | New token, on a phone |
|---|---|---|
| ![Risk and evidence](docs/risk-evidence.png) | ![Evidence ledger](docs/evidence-ledger.png) | ![New token on mobile](docs/mobile-new-token.png) |

## Who it is for

A trader or researcher looking at a Solana token they have not seen before,
usually a new one. In about ten seconds NEXUS answers: is the liquidity real,
who holds the supply, can someone still mint or freeze it, **can I get out
again, and at what loss**, and do the data sources agree? It says what it could
not check instead of guessing.

## How it works

```
CoinGecko API ─┐                       ┌─ Research   price, market cap, volume
               ├─► evidence ledger ◄───┼─ Liquidity  verified pools, reserves, pool age
Solana RPC ────┘   (E1, E2, ...)       ├─ Security   mint/freeze authority, Token-2022 extensions
                                       ├─ Holder     holder count, top-10 and largest-holder share
Jupiter quote API ────────────────────►├─ Exit       sell $100 / $1k / $10k: USD received, loss, route
                                       │
                         Skeptic ◄─────┘  warnings, evidence gaps, CoinGecko-vs-chain
                            │             cross-checks (F1, F2, ...)
                            ▼
                         Memo agent  ──► verifier ──► memo shown to the user
                         (Claude, or rules)   every number must match the E#/F# it cites
                            │
                         Auditor      sources, timestamp, reports reviewed
                         Risk score   0–100 from weighted warnings and gaps
```

- **Evidence ledger** (`evidence.py`): agents never pass bare numbers around.
  Each figure is recorded with an id, the exact endpoint it came from and a
  timestamp. The UI shows the id next to every metric, and the full ledger is
  at the bottom of each result.
- **Skeptic agent**: compares CoinGecko with the chain (decimals, mint
  authority, freeze authority, total supply, top-10 share), checks CoinGecko's
  own figures against each other (market cap above FDV, live price against the
  latest daily close) and raises
  warnings such as thin liquidity, a pool only minutes old, an active mint
  authority, concentrated supply, a sharp 7-day pump or a deep fall from the
  30-day high. Known issuer stablecoins (USDC, USDT,
  PYUSD) are recognised, so their issuer controls are explained, not
  flagged as a rug risk.
- **Exit agent** (Jupiter): a price on CoinGecko does not mean you can sell.
  The Exit agent asks Jupiter for real sell quotes ($100, $1,000 and $10,000
  of the token into USDC) and records the USD received, the value lost against
  the CoinGecko price and the route. The Skeptic turns the result into
  "No sell route" (honeypot-like), "Exit trap risk" (25%+ lost on $1,000) or
  "Costly exit" warnings, or a cross-check when Jupiter and CoinGecko agree.
- **Risk score** (`risk.py`): each warning has a weight (no sell route 45,
  exit trap 35, active mint authority 25, thin liquidity 20, ...), each
  evidence gap adds 3. The score maps to LOW / ELEVATED / HIGH / CRITICAL and
  the card lists the factors with their F# ids, so the score is explainable.
- **Memo agent** (`memo.py`): with `ANTHROPIC_API_KEY` set, Claude writes the
  memo from the ledger and findings, using structured output (a JSON schema)
  so each point carries its citations. Without a key (the default, and what
  the live app and the scout run), a deterministic writer builds the memo
  from the ledger: no LLM, no invented facts, the same input always gives the
  same memo, and every sentence still goes through the grounding verifier.
- **Grounding verifier**: extracts every number from each memo point
  (`$1.31M`, `40.78%`, `1,015,168`, ...) and checks it against the values of
  the ids that point cites. Points that fail are removed and listed as
  rejected, and the memo shows a grounding score ("4 of 4 points verified").
- **Radar** (`radar_view.py`): the app opens on the scout's live screening
  queue: new and trending pools investigated in parallel, ranked by risk,
  filterable by verdict and source, plotted on a liquidity-vs-activity map;
  pick a row to read its cited memo or open the full investigation.
- **Wallet check** (`wallet.py`, `wallet_view.py`): reads a wallet's token
  accounts from Solana RPC, prices them in one CoinGecko call, and runs the
  full investigation on the largest holdings, with the exit test sized to the
  position. It shows the wallet value, how much sits in high-risk tokens, what
  "sell everything now" would return, and unpriced dust as likely spam.
- **Track record** (`track.py`): every scout run saves what NEXUS said about
  each token (risk score, price, liquidity, sellable or not). 24 hours later
  the same tokens are checked again on CoinGecko and Jupiter: did they
  collapse (price or liquidity down 90%+, delisted, no longer sellable), fall
  50%+, or hold? The radar shows the result for the tokens NEXUS flagged HIGH
  or CRITICAL next to the rest, so its warnings can be checked against what
  happened. Raw data is in [`docs/track/`](docs/track/).
- **Scout** (`scout.py`): the agent acting on its own. It pulls new or
  trending pools from CoinGecko, skips SOL/USDC/USDT, investigates each new
  token and writes a brief ranked from highest to lowest risk.

## How CoinGecko API is used

CoinGecko onchain data is the core of every investigation (Solana network id
`solana`):

| Endpoint | Used for |
|---|---|
| `GET /onchain/networks/solana/tokens/{address}` | price, market cap, FDV, 24h volume, decimals, total supply |
| `GET /onchain/networks/solana/tokens/{address}/pools` | the token's pools by 24h volume: reserves, volume, DEX, pool creation time |
| `GET /onchain/networks/solana/pools/{address}` | confirms each pool really contains the token (base or quote) |
| `GET /onchain/networks/solana/tokens/{address}/info` | holder count and distribution, GeckoTerminal score, mint/freeze authority, honeypot flag, developer holdings |
| `GET /onchain/networks/solana/tokens/{address}/top_holders` | largest holders and their share of supply |
| `GET /onchain/networks/solana/pools/{address}/ohlcv/day` | 31 days of daily closes in the main pool: 7-day and 30-day change, drop from the 30-day high, and a check of the live price |
| `GET /onchain/networks/solana/new_pools` | newest pools, for the scout and the "Newest Solana pool" button |
| `GET /onchain/networks/solana/trending_pools` | trending pools, for the radar and `scout.py --source trending` |
| `GET /onchain/simple/networks/solana/token_price/{addresses}` | prices for every token in a wallet, in one call |

Data is attributed wherever it is shown ("Data provided by CoinGecko").

## How Solana is used

NEXUS reads the chain directly through Solana JSON-RPC and uses it to check
CoinGecko, not just to repeat it:

- `getAccountInfo` on the mint (raw and `jsonParsed`): mint authority, freeze
  authority, supply, decimals, the token program (SPL Token or Token-2022) and
  Token-2022 extensions. Risky extensions (permanent delegate, transfer fee,
  transfer hook, default account state, non-transferable, pausable) are flagged.
- `getTokenLargestAccounts` + `getTokenSupply`: on-chain top-10 share,
  compared with CoinGecko's holder data. The public RPC rate-limits this call,
  so it runs when `SOLANA_RPC_URL` points to your own RPC (the app says when
  it was skipped).
- `getTokenAccountsByOwner` (SPL Token and Token-2022): the tokens in a wallet,
  for the wallet check. Only the public address is read.
- **Jupiter** quote API (`lite-api.jup.ag/swap/v1/quote`): real sell routes
  through Solana DEXs, used to test whether a token can be sold and at what
  cost. Quotes only; nothing is signed or sent.

## Run it

Python 3.10 or newer.

```bash
git clone https://github.com/se4filod2121-pixel/nexus-ai-agents.git
cd nexus-ai-agents
pip install -r requirements.txt
cp .env.example .env        # add your keys to .env; it is gitignored
streamlit run app.py
```

`.env` settings:

| Variable | Needed | What for |
|---|---|---|
| `COINGECKO_API_KEY` | yes | CoinGecko Pro API key (the hackathon Analyst key works) |
| `ANTHROPIC_API_KEY` | no | Claude writes the memo; without it the deterministic writer does |
| `SOLANA_RPC_URL` | no | your own RPC, enables the on-chain holder cross-check (default: public mainnet RPC) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | no | the scout also posts its brief to Telegram |

The page is in English and Turkish: use the language switch at the top, or
open it with `?lang=tr`. With a Claude key the memo is written in the chosen
language; otherwise the deterministic memo is translated for display. Numbers
keep the ledger's format in both languages, so citations still match.

Reports can be shared as links: `?mint=<token address>` opens that token's
investigation and `?wallet=<address>` that wallet check (add `&lang=tr` for
Turkish); the **Share this report** button shows the link.

Try the example buttons (BONK, PYUSD on Token-2022, USDC) or
**Newest Solana pool**, which investigates a token listed minutes ago.

Run the scout:

```bash
python scout.py                      # 10 newest pools, brief in briefs/
python scout.py --source trending    # trending pools instead
python scout.py --watch 60           # repeat every hour
```

### Runs on its own every 6 hours

`.github/workflows/scout.yml` runs the scout every 6 hours on GitHub Actions
(and on demand from the Actions tab). It follows up the tokens flagged 24 hours
earlier, investigates the newest and the trending Solana pools, commits the
briefs to [`docs/briefs/`](docs/briefs/) and the track record to
[`docs/track/`](docs/track/), shows the briefs in the run summary, and posts to
Telegram when those secrets are set. Add the
keys as repository secrets (Settings → Secrets and variables → Actions):
`COINGECKO_API_KEY` (required), `ANTHROPIC_API_KEY`, `SOLANA_RPC_URL`,
`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (optional).

Run the tests (no network or keys needed):

```bash
pip install pytest
pytest -q
```

### Deploy on Streamlit Community Cloud

New app → this repo, branch `main`, file `app.py`. Under **Advanced settings →
Secrets** add:

```toml
COINGECKO_API_KEY = "your-key"
ANTHROPIC_API_KEY = "your-key"   # optional
```

## What was built from 1 December

NEXUS was started during the hackathon. The first commit (6 December 2026)
is the prototype: a Streamlit page in which five rule-based agents (Research,
Liquidity, Security, Skeptic, Auditor) showed CoinGecko token data, verified
pools and the mint's authorities. Built on top of it since then:

- the evidence ledger, with an id and source for every figure;
- the Holder agent (CoinGecko token info and top holders, on-chain largest accounts);
- Token-2022 extension checks and issuer-stablecoin handling in the Security agent;
- CoinGecko-vs-chain cross-checks, thin-liquidity and new-pool warnings in the Skeptic agent;
- the Memo agent (Claude with structured output, or rules) and the grounding verifier;
- 30-day price history from pool OHLCV, with pump and drawdown warnings;
- data-consistency checks (market cap vs FDV, live price vs daily close);
- the scout over new and trending pools, with briefs and Telegram, running every 6 hours on GitHub Actions (the `nexus-scout[bot]` commits);
- the Radar view: the scout's live screening queue (30 tokens, new and trending scanned in parallel), risk map and memo panel, showing the scout's last saved run at once while the live scan loads;
- the Exit agent: Jupiter sell quotes at three sizes, with no-route, exit-trap and costly-exit warnings;
- the 0–100 risk score with explained factors;
- the wallet check: every token in a wallet, its exit value and its risk, with the exit test capped at $50K per position;
- the track record: a 24-hour follow-up of every token the scout flagged;
- shareable report links (`?mint=`, `?wallet=`);
- error messages that never show API keys or the private RPC address;
- the redesigned UI with citation chips, grounding score and ledger, in English and Turkish, checked on phone, laptop (1366×768) and large-monitor sizes;
- tests for every agent, the verifier and the scout (`test_agents.py`).

The commit history shows each step.

## Limits

- Reserves are what each pool reports; they do not prove tradable depth.
- Pool flags and thresholds (in `agents.py`) are heuristics, not proof of manipulation.
- Exit quotes are Jupiter quotes at one moment, not executed trades; a
  token can still block selling later (for example through a freeze authority).
- Security checks cover authorities, Token-2022 extensions and CoinGecko's
  honeypot flag. They are not a smart-contract audit.
- Large holders include exchanges, pools and treasuries; concentration is a
  reason to look closer, not proof of risk.
- Not investment advice.

Data provided by [CoinGecko](https://www.coingecko.com/en/api).
