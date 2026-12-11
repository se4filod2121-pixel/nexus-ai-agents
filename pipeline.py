"""One investigation, end to end: fetch data, run the agents, write the memo.

Shared by the Streamlit app and the scout, so both run exactly the same checks.
"""
from agents import ManagerAgent
from memo import write_memo
from nexus_engine import (
    fetch_exit_quotes,
    fetch_largest_accounts,
    fetch_price_history,
    fetch_solana_mint_info,
    fetch_token_data,
    fetch_token_info,
    fetch_top_holders,
    verify_pool_membership,
)


def investigate(mint, with_memo=True, with_rpc_holders=True, exit_sizes=(100, 1_000, 10_000), viewer=None):
    """Return {"ok": True, "reports": ..., "memo": ...} or {"ok": False, "error": ...}."""
    mint = mint.strip()
    result = fetch_token_data(mint)
    if not result.get("ok"):
        return {"ok": False, "error": result.get("error", "CoinGecko data could not be loaded.")}

    pools = verify_pool_membership(mint, result.get("pools", []))
    main_pool = next((pool for pool in pools if pool.get("token_match") is True), None)
    token = result.get("token", {})
    data = {
        "mint": mint,
        "token": token,
        "exit_quotes": fetch_exit_quotes(mint, token.get("decimals"), token.get("price_usd"), exit_sizes)
        if exit_sizes else None,
        "pools": pools,
        "price_history": fetch_price_history(main_pool.get("address") if main_pool else None, mint),
        "mint_info": fetch_solana_mint_info(mint),
        "token_info": fetch_token_info(mint),
        "top_holders": fetch_top_holders(mint),
        "largest_accounts": fetch_largest_accounts(mint) if with_rpc_holders else None,
        "viewer": viewer,
    }
    reports = ManagerAgent().investigate(data)
    memo = write_memo(reports) if with_memo else None
    return {"ok": True, "reports": reports, "memo": memo, "token_info": data["token_info"], "token": token}
