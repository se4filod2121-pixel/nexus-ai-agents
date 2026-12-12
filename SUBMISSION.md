# Submission kit: Long Tail, AI Agents track

Answers for the Superteam Earn form and the demo video (deadline 15 Dec, 23:59 UTC).

## Links

- Live app: https://nexus-solana.streamlit.app (Turkish: https://nexus-solana.streamlit.app/?lang=tr)
- Repo: https://github.com/se4filod2121-pixel/nexus-ai-agents
- Demo video (≤ 3 min, public link): https://x.com/i/status/2131461476405682481 (also in the repo: https://github.com/se4filod2121-pixel/nexus-ai-agents/blob/main/docs/demo/nexus-demo.mp4)

## One-line pitch

NEXUS answers the three questions you should ask before buying a new Solana
token: is it real, can I get out, and what is already in my wallet. Eight
agents check CoinGecko data against the Solana chain, test a real exit through
Jupiter, score the risk 0–100 and write a memo in which every number cites its
source; a verifier drops any point that does not match the evidence.

## What it does

- **Radar** (opening screen): new and trending Solana pools from CoinGecko,
  each investigated in parallel, ranked by risk, with a "Sell $1k" column that
  shows what a $1,000 exit would really return.
- **Investigate a token**: Research, Liquidity, Security and Holder agents
  record every figure from the CoinGecko API and Solana RPC in an evidence
  ledger. The Exit agent asks Jupiter for sell quotes at $100, $1,000 and
  $10,000. The Skeptic cross-checks CoinGecko against the chain and against
  Jupiter and raises warnings: no sell route, exit trap, live mint authority,
  risky Token-2022 extensions, thin liquidity, a pool minutes old, a 7-day
  pump. The risk score weighs them; the Memo agent writes a cited verdict
  (a deterministic writer, no LLM; Claude with structured output only if a
  key is set), and the grounding verifier removes points whose numbers do not
  match their citations.
- **Wallet check**: paste any wallet address (read-only, nothing to sign).
  NEXUS prices every token with one CoinGecko call, investigates the largest
  holdings, sizes the exit test to each position and shows what "sell
  everything now" would return, which holdings are high risk, and the spam
  airdrops not to touch.
- **Track record**: every scout run saves what NEXUS said about each token;
  24 hours later the same tokens are checked again on CoinGecko and Jupiter
  (collapsed, fell or held). The radar shows how the tokens it flagged HIGH or
  CRITICAL fared against the rest, so its warnings can be checked.
- **Scout**: runs on its own every 6 hours on GitHub Actions over new and
  trending pools, follows up earlier calls and commits briefs and snapshots
  (the `nexus-scout[bot]` commits in the repo), optionally to Telegram.
- **Shareable reports**: `?mint=<token>` or `?wallet=<address>` opens a fresh
  report in one click.
- English and Turkish.

## How CoinGecko API is used

The onchain endpoints for Solana are the product's data: token data, the
token's pools, pool details (to confirm a pool really contains the token),
token info (holders, GeckoTerminal score, authorities, honeypot flag), top
holders, daily OHLCV (30-day history, pump and drawdown checks, live price vs
daily close), new pools and trending pools (radar and scout), and batch token
prices (wallet check). Every figure gets an evidence id with the endpoint it
came from, shown in the UI and the memo. The CoinGecko price is also the
benchmark the exit test is measured against.

## How Solana is used

- `getAccountInfo` on the mint: mint and freeze authority, supply, decimals,
  token program and Token-2022 extensions, cross-checked with CoinGecko.
- `getTokenLargestAccounts` + `getTokenSupply`: on-chain holder concentration.
- `getTokenAccountsByOwner`: the tokens in a wallet, for the wallet check.
- Jupiter quote API: real sell routes across Solana DEXs, to test whether a
  token can be sold and at what loss. Quotes only, no transactions.

## Why it fits the track

The track asks: does it act reliably on its own, and are its answers grounded
in data? NEXUS is built around exactly that, and it can prove it.

- **It checks its own calls, in public.** Every 6 hours the scout bot commits
  what NEXUS said about each new token; 24 hours later it checks them again.
  As of 11 Dec (118 tokens followed up), of the tokens flagged HIGH or
  CRITICAL, 75% lost half their value or could not be sold; of the rest, 31%.
  The numbers move with every run: the live table at the top of the README is
  the current one (raw data in `docs/track/`, every call timestamped in the
  bot's commit history before its follow-up).
- **It acts instead of trusting a price.** The Exit agent asks Jupiter to sell
  $100, $1,000 and $10,000 of the token. Most new pools have no sell route at
  all; NEXUS shows it before you buy.
- **Every answer is grounded.** Each figure gets an evidence id with the
  CoinGecko or Solana endpoint it came from. The memo is written by a
  deterministic writer (no LLM, nothing invented, same input, same memo), and a
  verifier still removes any point whose number does not match its citation.
- **Runs on its own.** The scout runs on GitHub Actions with no one at the
  keyboard (the `nexus-scout[bot]` commits).
- **Explainable and honest about gaps.** The risk score lists each factor with
  its finding id; missing data becomes an "evidence gap"; NEXUS never says a
  token is "safe to buy".

## How it meets the judging criteria

| Criterion | NEXUS |
|---|---|
| Useful for a specific user | A Solana trader about to buy a new token, or checking a wallet: "can I get out, and at what loss?" |
| CoinGecko data drives the product | 9 onchain endpoints (token, pools, pool, info, top holders, OHLCV, new pools, trending pools, batch prices); every figure cites one |
| Works end to end | Live app, `pip install -r requirements.txt && streamlit run app.py`, 37 tests, a bot that has run unattended since 7 Dec |
| Meaningful Solana integration | Mint/freeze authority, Token-2022 extensions, supply and largest accounts from Solana RPC, cross-checked with CoinGecko; real sell routes from Jupiter |
| Clear design and demo | Radar, investigation and wallet views in English and Turkish; 2-minute demo |

## Demo video script (about 2 minutes)

1. **Hook, track record.** The radar's track-record card: of the tokens NEXUS
   flagged HIGH or CRITICAL, 75% lost half their value or could not be sold
   within a day; of the rest, 37% (the numbers at recording time, 11 Dec; the
   live table at the top of the README has the current ones). Checked by a
   bot, in public.
2. **Problem.** Many buyers lose money not on price but because they cannot
   get out. NEXUS checks a token before you buy it, with CoinGecko data
   checked against Solana.
3. **Radar.** New and trending pools from CoinGecko, investigated in parallel
   and ranked by risk. The "Sell $1k" column is a live Jupiter quote: most new
   tokens have no sell route.
4. **Memo.** Click a row: risk score 0–100, every point tied to evidence.
5. **A new token.** Critical: no route to sell even $100, one wallet holds the
   supply; the score is the sum of its factors.
6. **BONK for contrast.** No risk signals, under 1% lost selling $10,000.
7. **Grounding.** Evidence ids point to the exact CoinGecko or Solana
   endpoint; a deterministic writer (no LLM) builds the memo and a verifier
   removes any point that does not match its source.
8. **Wallet.** A public exchange wallet: every position sell-tested, what
   selling everything returns, spam airdrops set aside. Read-only.
9. **Autonomy.** The scout runs every 6 hours on GitHub Actions and commits
   its calls before checking them a day later.
10. **Close.** "Every number traceable. Every exit tested. Data by CoinGecko,
    checked on Solana."

## Before submitting

- [ ] Analyst key claimed (form closes 12 Dec, 23:59 UTC) and set as `COINGECKO_API_KEY`
- [x] App deployed, keys only in Streamlit secrets, live link above
- [x] Demo video uploaded (YouTube, Loom or X), viewable by link
- [x] Optional: build-in-public post on X tagging @coingecko_api and @superteam
- [x] Submitted on Superteam Earn, AI Agents track only (11 Dec)
