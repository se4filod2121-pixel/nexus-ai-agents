"""Wallet scan: every token a Solana wallet holds, checked by the same agents.

Reads the wallet's token accounts from the chain, prices them with
CoinGecko, and investigates the largest holdings in parallel. The exit test
is sized to the real position, so it answers "if I sold all of it now, what
would I get?". Tokens CoinGecko has no price for are listed apart: unpriced
tokens that arrive unasked are a common way to lure wallets into scams.
"""
import re
from concurrent.futures import ThreadPoolExecutor

from nexus_engine import fetch_token_prices, fetch_wallet_tokens
from pipeline import investigate

ADDRESS = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")
DUST_USD = 1.0
# Exit tests above this size say more about a single giant trade than about the
# token (a $500M sell has no route even for a blue chip), so large positions are
# tested at this size and the result is applied to the whole position.
EXIT_CAP_USD = 50_000


def is_address(text):
    return bool(ADDRESS.fullmatch((text or "").strip()))


def scan_wallet(owner, max_tokens=12, workers=4):
    """Return {"ok", "holdings", "unpriced", "dust", "total_usd"} or {"ok": False, "error"}."""
    owner = (owner or "").strip()
    if not is_address(owner):
        return {"ok": False, "error": "That does not look like a Solana wallet address."}
    balances = fetch_wallet_tokens(owner)
    if not balances.get("ok"):
        return {"ok": False, "error": balances.get("error")}
    tokens = balances["tokens"]
    if not tokens:
        return {"ok": True, "holdings": [], "unpriced": [], "dust": [], "total_usd": 0.0}

    prices = fetch_token_prices(tokens)
    priced = sorted(
        ({"mint": mint, "amount": amount, "price_usd": prices[mint], "value_usd": amount * prices[mint]}
         for mint, amount in tokens.items() if mint in prices),
        key=lambda h: -h["value_usd"],
    )
    unpriced = [{"mint": mint, "amount": amount} for mint, amount in tokens.items() if mint not in prices]
    worth = [h for h in priced if h["value_usd"] >= DUST_USD]
    dust = [h for h in priced if h["value_usd"] < DUST_USD]
    checked, skipped = worth[:max_tokens], worth[max_tokens:]

    def run(holding):
        size = max(1, min(round(holding["value_usd"]), EXIT_CAP_USD))
        return {**holding, "exit_size_usd": size, "exit_capped": holding["value_usd"] > EXIT_CAP_USD,
                **investigate(holding["mint"], with_rpc_holders=False, exit_sizes=(size,), viewer=owner)}

    with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        holdings = list(executor.map(run, checked))
    return {
        "ok": True,
        "holdings": holdings,
        "not_checked": skipped,
        "unpriced": unpriced,
        "dust": dust,
        "total_usd": sum(h["value_usd"] for h in priced),
    }
