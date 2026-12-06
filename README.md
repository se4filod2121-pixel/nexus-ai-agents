# NEXUS: Multi-Agent Token Check for Solana

Enter a Solana token address and NEXUS runs five rule-based agents over CoinGecko Onchain data
and Solana RPC. Each agent writes a report; a Skeptic agent challenges them and an Auditor
agent records the sources and time. The tool says "no evidence" instead of guessing.

Data by CoinGecko API.

## What it checks

- **Research Agent**: name, price, market cap, FDV, volume from CoinGecko.
- **Liquidity Agent**: pools that really contain the token, reported reserves, 24h volume,
  and pools flagged by heuristics (no volume in 6h, reserve far above volume).
- **Security Agent**: mint authority and freeze authority read from the token's mint account.
- **Skeptic Agent**: cross-checks (e.g. CoinGecko vs on-chain decimals), lists evidence gaps.
- **Auditor Agent**: source, network and timestamp of the check.

The agents are deterministic Python rules, not an LLM. No finding is a security audit.

## How CoinGecko API is used

- `GET /onchain/networks/solana/tokens/{mint}?include=top_pools`: token data and top pools.
- `GET /onchain/networks/solana/pools/{address}?include=base_token,quote_token`:
  confirms each pool really contains the token.

## How Solana is used

- `getAccountInfo` on the mint (Solana RPC) to read mint authority, freeze authority,
  supply and decimals.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env      # put your CoinGecko API key in .env (never commit it)
streamlit run app.py
```

On Streamlit Community Cloud, set `COINGECKO_API_KEY` under Secrets instead of using `.env`.

## Limits

- Reserves are values reported by the data provider, not proof of tradable depth.
- Pool flags are heuristics (thresholds in `agents.py`), not proof of manipulation.
- Authority checks cover mint and freeze authority only.
- Not investment advice.
