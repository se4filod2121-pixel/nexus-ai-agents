"""Wallet view: paste a wallet address, see the risk of everything it holds."""
from html import escape

import pandas as pd
import streamlit as st

from agents import short_address
from radar_view import SHORT, VERDICT_STYLE, token_detail
from wallet import scan_wallet


@st.cache_data(ttl=180, show_spinner=False)
def cached_scan(owner):
    return scan_wallet(owner)


def _sell_all(holding):
    quotes = (holding.get("reports", {}).get("exit") or {}).get("quotes") or []
    return quotes[0] if quotes else None


def _received_for_position(holding, quote):
    """USD for the whole position: a capped test is scaled to the position's value."""
    if holding.get("exit_capped") and quote.get("size_usd"):
        return quote["received_usd"] * holding["value_usd"] / quote["size_usd"]
    return quote["received_usd"]


def render(t, money_short, open_investigation):
    st.markdown(f"### 👛 {t('Wallet check')}")
    st.caption(t("Paste any Solana wallet address. NEXUS reads its token balances from the chain and runs every agent on each holding, including a live test of selling the whole position. Read-only: nothing to connect or sign, nothing stored."))
    with st.form("wallet_form"):
        owner = st.text_input(t("Solana wallet address"), key="wallet_input",
                              placeholder=t("Paste a wallet address (not a token mint)"))
        submitted = st.form_submit_button(f"👛 {t('CHECK WALLET')}", width="stretch")
    if submitted:
        st.session_state["wallet_owner"] = owner.strip()
        st.query_params["wallet"] = owner.strip()
    owner = st.session_state.get("wallet_owner")
    if not owner:
        st.info(t("Tip: paste your own wallet to see which of your tokens carry the most risk and what you would get if you sold them now."))
        return

    with st.spinner(t("Reading the wallet and checking each token...")):
        scan = cached_scan(owner)
    if not scan.get("ok"):
        st.error(t(scan.get("error") or "The wallet could not be read."))
        return
    holdings = [h for h in scan["holdings"] if h.get("ok")]
    if not holdings and not scan["unpriced"]:
        st.info(t("No token balances found in this wallet."))
        return

    # --- Summary
    checked_value = sum(h["value_usd"] for h in holdings)
    risky = [h for h in holdings if (h["reports"].get("risk") or {}).get("band") in ("HIGH", "CRITICAL")]
    risky_value = sum(h["value_usd"] for h in risky)
    exit_value = 0.0
    for h in holdings:
        quote = _sell_all(h)
        if quote and not quote.get("error"):
            exit_value += _received_for_position(h, quote)
    lost = (1 - exit_value / checked_value) * 100 if checked_value else 0
    tiles = [
        (t("WALLET VALUE (COINGECKO)"), money_short(scan["total_usd"]), "#dbe6ff"),
        (t("IN HIGH-RISK TOKENS"), money_short(risky_value), "#ff5d73" if risky_value else "#3ddc97"),
        (t("IF SOLD NOW (JUPITER)"), money_short(exit_value), "#55e6d0"),
        (t("LOST TO EXIT"), f"{lost:.1f}%", "#ff8a4c" if lost >= 10 else "#3ddc97"),
        (t("UNPRICED TOKENS"), len(scan["unpriced"]), "#f5b544" if scan["unpriced"] else "#3ddc97"),
    ]
    st.markdown(
        '<div class="stat-strip">' + "".join(
            f'<div class="stat"><div class="stat-value" style="color:{color}">{value}</div>'
            f'<div class="stat-label">{escape(label)}</div></div>' for label, value, color in tiles
        ) + "</div>",
        unsafe_allow_html=True,
    )
    st.caption(f"{t('Wallet')} `{short_address(owner)}` · {len(holdings)} {t('holdings checked')}"
               + (f" · {len(scan['not_checked'])} {t('smaller holdings not checked')}" if scan.get("not_checked") else "")
               + (f" · {len(scan['dust'])} {t('dust balances under $1')}" if scan.get("dust") else ""))

    # --- Holdings, riskiest first
    holdings.sort(key=lambda h: -((h["reports"].get("risk") or {}).get("score") or 0))
    rows = []
    for h in holdings:
        findings = h["reports"].get("research", {}).get("findings", {})
        risk = h["reports"].get("risk") or {}
        verdict = (h.get("memo") or {}).get("verdict", "INSUFFICIENT_DATA")
        quote = _sell_all(h)
        if not quote:
            sell = "—"
        elif quote.get("error"):
            sell = f"⛔ {t('NO ROUTE')}"
        else:
            sell = f"{money_short(_received_for_position(h, quote))} ({-quote['loss_pct']:+.1f}%)"
            if h.get("exit_capped"):
                sell += f" · {t('tested on')} {money_short(quote['size_usd'])}"
        rows.append({
            t("Token"): str(findings.get("symbol") or "?").upper()[:12],
            t("Value"): money_short(h["value_usd"]),
            t("Score"): int(risk.get("score") or 0),
            t("Risk"): f"{VERDICT_STYLE[verdict][0]} {t(SHORT[verdict])}",
            t("Sell all now"): sell,
        })
    event = st.dataframe(
        pd.DataFrame(rows), hide_index=True, width="stretch", on_select="rerun",
        selection_mode="single-row", key="wallet_table",
        column_config={t("Score"): st.column_config.ProgressColumn(t("Score"), min_value=0, max_value=100, format="%d")},
    )
    st.caption(t("Sell all now: what selling the whole position on Jupiter would return right now, and the change against its CoinGecko value."))
    if any(h.get("exit_capped") for h in holdings):
        st.caption(t("Positions above $50K are tested with a $50K sell and the result is applied to the whole position; selling all of a very large position at once would usually cost more."))
    selected = event.selection.rows[0] if event and event.selection and event.selection.rows else 0
    if holdings:
        token_detail(holdings[selected], t, open_investigation, key="wallet_open")

    if scan["unpriced"]:
        with st.expander(f"⚠️ {len(scan['unpriced'])} {t('tokens without a CoinGecko price (possible spam airdrops)')}"):
            st.warning(t("Tokens that arrive unasked and have no market price are a common lure: their names often point to fake claim sites that drain wallets. Do not visit links in their names and do not sign anything to claim or sell them."))
            st.table(pd.DataFrame([
                {t("Mint"): short_address(u["mint"]), t("Amount"): f"{u['amount']:,.4g}"} for u in scan["unpriced"][:30]
            ]))
