"""One investigation, end to end: fetch data, run the agents, write the memo.

Shared by the Streamlit app and the scout, so both run exactly the same checks.
"""
import tracing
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


def _summary(result):
    """Short, size-free description of a fetch result for the trace."""
    if result is None:
        return "no data"
    if isinstance(result, list):
        return f"{len(result)} items"
    if isinstance(result, dict):
        if result.get("ok") is False:
            return f"error: {result.get('error', 'failed')}"
        return "ok"
    return type(result).__name__


def investigate(mint, with_memo=True, with_rpc_holders=True, exit_sizes=(100, 1_000, 10_000), viewer=None):
    """Return {"ok": True, "reports": ..., "memo": ...} or {"ok": False, "error": ...}."""
    mint = mint.strip()
    with tracing.agent_span("NEXUS", **{"nexus.mint": mint}) as span:
        outcome = _investigate(mint, with_memo, with_rpc_holders, exit_sizes, viewer)
        if outcome.get("ok"):
            reports = outcome["reports"]
            span.set_attribute("nexus.risk.score", reports.get("risk", {}).get("score"))
            span.set_attribute("nexus.risk.band", reports.get("risk", {}).get("band"))
            span.set_attribute("nexus.evidence.count", len(reports.get("evidence", [])))
        else:
            span.set_attribute("nexus.error", outcome.get("error"))
        return outcome


def _investigate(mint, with_memo, with_rpc_holders, exit_sizes, viewer):
    call = tracing.call_tool
    result = call("coingecko_token_data", fetch_token_data, mint,
                  description="CoinGecko onchain token and pools", summary=_summary)
    if not result.get("ok"):
        return {"ok": False, "error": result.get("error", "CoinGecko data could not be loaded.")}

    pools = call("solana_verify_pools", verify_pool_membership, mint, result.get("pools", []),
                 description="Check on Solana RPC that each pool holds this mint", summary=_summary)
    main_pool = next((pool for pool in pools if pool.get("token_match") is True), None)
    token = result.get("token", {})
    data = {
        "mint": mint,
        "token": token,
        "exit_quotes": call("jupiter_exit_quotes", fetch_exit_quotes, mint, token.get("decimals"),
                            token.get("price_usd"), exit_sizes,
                            description="Jupiter sell quotes back to USDC", summary=_summary)
        if exit_sizes else None,
        "pools": pools,
        "price_history": call("coingecko_price_history", fetch_price_history,
                              main_pool.get("address") if main_pool else None, mint,
                              description="CoinGecko daily OHLCV", summary=_summary),
        "mint_info": call("solana_mint_info", fetch_solana_mint_info, mint,
                          description="Mint and freeze authority from Solana RPC", summary=_summary),
        "token_info": call("coingecko_token_info", fetch_token_info, mint,
                           description="CoinGecko token info", summary=_summary),
        "top_holders": call("coingecko_top_holders", fetch_top_holders, mint,
                            description="CoinGecko top holders", summary=_summary),
        "largest_accounts": call("solana_largest_accounts", fetch_largest_accounts, mint,
                                 description="Largest token accounts from Solana RPC", summary=_summary)
        if with_rpc_holders else None,
        "viewer": viewer,
    }
    reports = ManagerAgent().investigate(data)
    memo = write_memo(reports) if with_memo else None
    return {"ok": True, "reports": reports, "memo": memo, "token_info": data["token_info"], "token": token}
