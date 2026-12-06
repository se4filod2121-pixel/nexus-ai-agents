# Submission kit: Long Tail, AI Agents track

Answers for the Superteam Earn form and the demo video. Fill in the two links
marked TODO before submitting (deadline 15 Dec, 23:59 UTC).

## Links

- Live app: TODO (Streamlit Community Cloud URL)
- Repo: https://github.com/se4filod2121-pixel/nexus-ai-agents
- Demo video (≤ 3 min, public link): TODO

## One-line pitch

NEXUS is a due-diligence agent for Solana tokens: seven agents check CoinGecko
data against the Solana chain and write a memo in which every number cites its
source, and a verifier drops any point that does not match the evidence.

## What it does

Paste a Solana token address (or let the scout pick new pools). The Research,
Liquidity, Security and Holder agents record every figure from the CoinGecko
API and Solana RPC in an evidence ledger. A Skeptic agent cross-checks
CoinGecko against the chain (decimals, mint and freeze authority, supply,
top-10 share) and raises warnings: thin liquidity, a pool minutes old, live
mint authority, risky Token-2022 extensions, concentrated supply. The Memo
agent (Claude with structured output, or a rule-based writer) writes a verdict
and 3–6 points, each citing ledger ids. A grounding verifier checks every
number in every point against what it cites and removes points that fail.
The scout runs all of this on its own over new or trending pools and writes a
ranked brief, optionally to Telegram.

## How CoinGecko API is used

The onchain endpoints for Solana are the product's data: token data,
the token's pools, pool details (to confirm a pool really contains the token),
token info (holders, GeckoTerminal score, authorities, honeypot flag),
top holders, new pools and trending pools. Every figure from them gets an
evidence id with the endpoint it came from, shown in the UI and the memo.

## How Solana is used

NEXUS reads the mint account over Solana RPC (`getAccountInfo`) for mint and
freeze authority, supply, decimals, the token program and Token-2022
extensions, and `getTokenLargestAccounts` + `getTokenSupply` for on-chain
holder concentration. These are used to cross-check CoinGecko: when the two
disagree, the Skeptic raises it.

## Why it fits the track

- Grounded: no number reaches the reader without an evidence id, and the
  verifier enforces it (grounding score shown on every memo).
- Acts on its own: the scout screens new pools without a human in the loop.
- Honest about gaps: missing data becomes an "evidence gap", not a guess;
  "finding no issue is not proof of safety".

## Demo video script (about 3 minutes)

1. **0:00–0:20, problem.** "A new Solana token launches every few seconds. Before
   you touch one you want to know: is the liquidity real, who holds it, can
   someone still mint it, and do the data sources even agree?"
2. **0:20–1:10, BONK.** Click BONK. Show the green memo, point at a citation chip
   (E7), scroll to the same id in the evidence ledger with its CoinGecko
   endpoint. Point at "grounding check: 4 of 4 points verified" and the
   Skeptic's cross-checks (CoinGecko and the chain agree on authorities and supply).
3. **1:10–1:50, a token minutes old.** Click "Newest Solana pool". The memo
   turns red: thin liquidity, pool minutes old, cited to F1/F2. "It tells you
   what it could not check, too."
4. **1:50–2:20, nuance.** Click PYUSD: Token-2022 extensions and issuer
   controls are explained as an issuer stablecoin's design, not flagged as a
   rug. Open "What do E# and F# mean?" and explain the verifier: a point whose number does not match its citation is removed.
5. **2:20–2:50, autonomy.** Terminal: `python scout.py --limit 5`. Open the
   brief: ranked tokens, each reason with its citations; mention `--watch` and
   Telegram.
6. **2:50–3:00, close.** "NEXUS: every number traceable. Data by CoinGecko,
   checked on Solana."

## Before submitting

- [ ] Analyst key claimed (form closes 12 Dec, 23:59 UTC) and set as `COINGECKO_API_KEY`
- [ ] App deployed, keys only in Streamlit secrets, live link above
- [ ] Demo video uploaded (YouTube, Loom or X), viewable by link
- [ ] Optional: build-in-public post on X tagging @coingecko_api and @superteam
- [ ] Submitted on Superteam Earn, AI Agents track only
