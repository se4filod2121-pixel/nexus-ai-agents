# Submission kit: Long Tail, AI Agents track

Answers for the Superteam Earn form and the demo video. Fill in the video link
marked TODO before submitting (deadline 15 Dec, 23:59 UTC).

## Links

- Live app: https://nexus-solana.streamlit.app (Turkish: https://nexus-solana.streamlit.app/?lang=tr)
- Repo: https://github.com/se4filod2121-pixel/nexus-ai-agents
- Demo video (≤ 3 min, public link): TODO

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
  pump. The risk score weighs them; the Memo agent (Claude with structured
  output, or rules) writes a cited verdict, and the grounding verifier removes
  points whose numbers do not match their citations.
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

- Grounded: no number reaches the reader without an evidence id, and the
  verifier enforces it (grounding score on every memo).
- Acts, not just reads: it tests the exit on Jupiter instead of trusting a
  price, and the scout screens new pools daily without a human in the loop.
- Explainable: the risk score lists each factor with its finding id.
- Accountable: the track record checks its own calls 24 hours later, in public.
- Honest about gaps: missing data becomes an "evidence gap", and NEXUS never
  says a token is "safe to buy"; finding no issue is not proof of safety.

## Demo video script (about 3 minutes)

1. **0:00–0:20, problem.** "Thousands of Solana tokens launch every day. Most
   people lose money not on price, but because they cannot get out. NEXUS asks:
   is it real, can I get out, and what is in my wallet?"
2. **0:20–0:55, Radar.** The app opens on the radar: new and trending pools,
   already investigated and ranked. Point at the "Sell $1k" column: one token
   returns $640 of $1,000, another has no sell route at all. Filter
   "Critical". Click a row: the cited memo opens beside the queue.
3. **0:55–1:40, can you get out?** Open the full investigation of a critical
   token. Show the risk card (score, factors with F# ids), then the
   "Can you get out?" table: $100 / $1k / $10k, USD received, loss, route.
   Then click BONK for contrast: LOW risk, under 1% lost on $10k, and the
   cross-check "Jupiter agrees with the CoinGecko price".
4. **1:40–2:10, grounding.** Point at a citation chip (E7) and the same id in
   the evidence ledger with its CoinGecko endpoint. "Grounding check: 4 of 4
   points verified": a point whose number does not match its citation is
   removed. Click PYUSD: issuer controls explained, not flagged as a rug.
5. **2:10–2:40, wallet check.** Switch to "Wallet", paste a public wallet. Wallet
   value, how much sits in high-risk tokens, what selling everything now
   would return, spam airdrops listed separately. "No wallet connection, no
   signature: it only reads the public address."
6. **2:40–2:55, autonomy and track record.** Back on the radar: the "Track
   record" card ("of the tokens NEXUS flagged HIGH or CRITICAL, X% collapsed
   within 24 hours"). Then the repo's commit list: `nexus-scout[bot]` runs
   every 6 hours with no one at the keyboard.
7. **2:55–3:00, close.** "NEXUS: every number traceable, every exit tested.
   Data by CoinGecko, checked on Solana."

## Before submitting

- [ ] Analyst key claimed (form closes 12 Dec, 23:59 UTC) and set as `COINGECKO_API_KEY`
- [x] App deployed, keys only in Streamlit secrets, live link above
- [ ] Demo video uploaded (YouTube, Loom or X), viewable by link
- [ ] Optional: build-in-public post on X tagging @coingecko_api and @superteam
- [ ] Submitted on Superteam Earn, AI Agents track only
