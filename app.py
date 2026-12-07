from html import escape

import pandas as pd
import streamlit as st

from agents import short_address
from evidence import format_value
from nexus_engine import fetch_new_pools
from pipeline import investigate

st.set_page_config(
    page_title="NEXUS | Grounded due diligence for Solana tokens",
    page_icon="🌐",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background: radial-gradient(circle at 75% 0%, #14234a 0%, #080d1c 42%, #060a14 100%);
    color: #e8efff;
}
header[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 2rem; max-width: 1500px;}
h1, h2, h3 {color: #f1f5ff;}
p, label, span {color: #c5d2ed;}
.nexus-hero {
    padding: 24px;
    border: 1px solid #244b82;
    border-radius: 20px;
    background: linear-gradient(120deg,#111b35,#10152b 60%,#102b49);
    margin-bottom: 18px;
}
.nexus-logo {
    font-size: 42px;
    font-weight: 900;
    letter-spacing: 5px;
    background: linear-gradient(90deg,#8b5cf6,#22d3ee);
    -webkit-background-clip: text;
    color: transparent;
}
.nexus-sub {color:#a9bddf;font-size:16px;}
.panel {
    background: linear-gradient(145deg,#111b30,#0c1426);
    border: 1px solid #263b60;
    border-radius: 16px;
    padding: 18px;
    min-height: 125px;
    margin-bottom: 12px;
}
.agent {
    background: #101b31;
    border: 1px solid #28466e;
    border-radius: 13px;
    padding: 15px 10px;
    text-align: center;
    min-height: 115px;
}
.agent-name {font-weight:700;color:#e8efff;font-size:15px;}
.agent-desc {font-size:12px;color:#9db2d4;margin-top:7px;}
.tag {
    display:inline-block;
    color:#5eead4;
    border:1px solid #147d78;
    background:#073b3b;
    border-radius:20px;
    padding:3px 10px;
    font-size:11px;
    margin-top:8px;
}
.small-muted {color:#91a5c8;font-size:12px;}
div[data-testid="stMetric"] {
    background:#101b30;
    border:1px solid #263b60;
    border-radius:13px;
    padding:13px;
}
.stButton button,
div[data-testid="stFormSubmitButton"] button {
    background:linear-gradient(90deg,#7048ef,#13bde8);
    color:white;
    border:0;
    border-radius:10px;
    font-weight:700;
    min-height:45px;
}
.stButton button p,
div[data-testid="stFormSubmitButton"] button p {color:white;}
div[data-testid="stFormSubmitButton"] button:hover {
    filter:brightness(1.12);
    color:white;
    border:0;
}
div[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {
    background:#0f2238;
    border:1px solid #1f5a86;
    border-radius:12px;
}
div[data-testid="stAlertContentInfo"] p {color:#cfe0ff;}
hr {border-color:#263b60;}
.verdict {
    border-radius:14px; padding:16px 18px; margin:6px 0 12px 0;
    border:1px solid #2b4f7d; background:#0f1d33;
}
.verdict-HIGH_RISK {border-color:#b4374a; background:#2a1018;}
.verdict-REVIEW_REQUIRED {border-color:#b88a2a; background:#291f0c;}
.verdict-INSUFFICIENT_DATA {border-color:#5a6b85; background:#141b28;}
.verdict-LOW_RISK_SIGNALS {border-color:#1f8a6a; background:#0b2a22;}
.verdict-label {font-weight:800; letter-spacing:1px; font-size:13px; color:#e8efff;}
.verdict-headline {font-size:18px; font-weight:700; color:#f1f5ff; margin-top:4px;}
.cite {
    display:inline-block; font-size:11px; padding:1px 6px; margin-left:4px;
    border-radius:8px; border:1px solid #2d5a8c; color:#8fc3ff; background:#0d2036;
}
</style>
""", unsafe_allow_html=True)

def pick(data, *keys):
    if not isinstance(data, dict):
        return None
    for key in keys:
        value = data.get(key)
        if value is not None and value != "":
            return value
    return None

def money(value):
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "No data"
    if 0 < abs(amount) < 0.01:
        return f"${amount:.8f}".rstrip("0")
    return f"${amount:,.2f}"

def money_short(value):
    """Compact dollar amount for metric cards, so it fits on narrow screens."""
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "No data"
    for limit, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(amount) >= limit:
            return f"${amount / limit:,.2f}{suffix}"
    if 0 < amount < 0.0001:
        # $0.00000183 -> $0.0₅183: the subscript counts the zeros after "0.".
        digits = f"{amount:.12f}".split(".")[1]
        zeros = len(digits) - len(digits.lstrip("0"))
        significant = digits[zeros:zeros + 4].rstrip("0") or "0"
        return f"$0.0{str(zeros).translate(str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉'))}{significant}"
    return money(amount)

DEX_NAMES = {
    "raydium": "Raydium", "raydium-clmm": "Raydium CLMM", "raydium-cp": "Raydium CPMM",
    "orca": "Orca", "meteora": "Meteora", "meteora-dlmm": "Meteora DLMM",
    "pumpswap": "PumpSwap", "phoenix": "Phoenix", "lifinity": "Lifinity",
}

def dex_label(dex_id):
    if not dex_id:
        return None
    return DEX_NAMES.get(dex_id, dex_id.replace("-", " ").title())

def show_list(title, values):
    st.markdown(f"#### {title}")
    if not values:
        st.caption("Nothing in this category.")
        return
    for item in values:
        st.write("•", item)

def cite(evidence_id):
    return f'<span class="cite">{escape(evidence_id)}</span>' if evidence_id else ""

def source_help(evidence_id, ledger):
    item = ledger.get(evidence_id)
    return f"{evidence_id} · {item['source']}" if item else None

EXAMPLES = {
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "PYUSD (Token-2022)": "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo",
    "USDC": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
}

@st.cache_data(ttl=120, show_spinner=False)
def cached_investigation(mint):
    return investigate(mint)

st.markdown("""
<div class="nexus-hero">
  <div class="nexus-logo">NEXUS</div>
  <div style="font-size:21px;font-weight:700;">
    A grounded due-diligence agent for Solana tokens
  </div>
  <div class="nexus-sub">
    Seven agents collect, cross-check and challenge CoinGecko and Solana data,
    then write a memo in which every number is traced to its source.
  </div>
  <div style="margin-top:15px;color:#55e6d0;">
    ● SYSTEM READY &nbsp;&nbsp; | &nbsp;&nbsp; SOLANA MAINNET
  </div>
</div>
""", unsafe_allow_html=True)

st.markdown("### 🔎 Token Investigation")
if "mint_input" not in st.session_state:
    st.session_state["mint_input"] = ""

example_cols = st.columns(len(EXAMPLES) + 1)
for col, (label, address) in zip(example_cols, EXAMPLES.items()):
    if col.button(label, width="stretch"):
        st.session_state["mint_input"] = address
        st.session_state["run_now"] = True
if example_cols[-1].button("🆕 Newest Solana pool", width="stretch"):
    newest = fetch_new_pools(limit=1)
    if newest:
        st.session_state["mint_input"] = newest[0]["token"]
        st.session_state["run_now"] = True
    else:
        st.warning("Could not load new pools from CoinGecko.")

with st.form("investigation_form"):
    mint = st.text_input(
        "Solana token mint address",
        key="mint_input",
        placeholder="Paste a token mint address, or pick an example above",
    )
    submitted = st.form_submit_button("🚀 START INVESTIGATION", width="stretch")

if submitted or st.session_state.pop("run_now", False):
    if not mint.strip():
        st.warning("Enter a Solana token address first.")
    else:
        with st.spinner("NEXUS agents are investigating..."):
            outcome = cached_investigation(mint.strip())
        if not outcome.get("ok"):
            st.error(outcome.get("error"))
            st.stop()
        st.session_state["nexus"] = outcome

AGENT_CARDS = [
    ("🔎", "Research Agent", "research", "Price, market cap and volume"),
    ("💧", "Liquidity Agent", "liquidity", "Pools by volume, reserve sanity"),
    ("🛡️", "Security Agent", "security", "Authorities, Token-2022, honeypot"),
    ("👥", "Holder Agent", "holders", "Concentration and holder count"),
    ("⚖️", "Skeptic Agent", "skeptic", "Cross-checks CoinGecko vs chain"),
    ("📋", "Auditor Agent", "auditor", "Evidence trail"),
    ("📝", "Memo Agent", None, "Cited memo, numbers verified"),
]

if "nexus" not in st.session_state:
    st.markdown("### 🧠 Multi-Agent Orchestration")
    st.caption("A Manager agent runs seven specialists on every investigation.")
    cols = st.columns(4)
    for index, (symbol, name, _, desc) in enumerate(AGENT_CARDS):
        with cols[index % 4]:
            st.markdown(
                f'<div class="agent"><div style="font-size:25px">{symbol}</div>'
                f'<div class="agent-name">{name}</div>'
                f'<div class="agent-desc">{desc}</div>'
                f'<div class="tag">READY</div></div>',
                unsafe_allow_html=True,
            )
            st.write("")
    st.info("Pick an example or paste a token mint address to start.")
    st.caption("Data provided by [CoinGecko](https://www.coingecko.com/en/api) · on-chain checks via Solana RPC")
    st.stop()

outcome = st.session_state["nexus"]
reports = outcome["reports"]
memo = outcome.get("memo") or {}
ledger_items = reports.get("evidence", [])
ledger = {item["id"]: item for item in ledger_items}
research = reports.get("research", {})
findings = research.get("findings", {})
liquidity = reports.get("liquidity", {})
security = reports.get("security", {})
holders = reports.get("holders", {})
skeptic = reports.get("skeptic", {})
auditor = reports.get("auditor", {})
mint_info = security.get("mint_info", {})

st.markdown("---")
name = findings.get("name") or "Unknown token"
symbol = str(findings.get("symbol") or "—").upper()
st.markdown(f"## {escape(str(name))} ({escape(symbol)})")
st.caption(f"Mint `{findings.get('address') or ''}`")

# --- Memo first: the answer, then the evidence behind it.
verdict = memo.get("verdict", "INSUFFICIENT_DATA")
st.markdown(
    f'<div class="verdict verdict-{escape(verdict)}">'
    f'<div class="verdict-label">📝 MEMO AGENT · {escape(verdict.replace("_", " "))}</div>'
    f'<div class="verdict-headline">{escape(memo.get("headline", ""))}</div></div>',
    unsafe_allow_html=True,
)
for point in memo.get("points", []):
    chips = "".join(cite(c) for c in point.get("citations", []))
    st.markdown(f"- {escape(point['text'])} {chips}", unsafe_allow_html=True)

score = memo.get("grounding_score")
rejected = memo.get("rejected_points", [])
meta = [f"Written by {memo.get('author', 'unknown')}"]
if score is not None:
    meta.append(f"grounding check: {len(memo.get('points', []))} of {len(memo.get('points', [])) + len(rejected)} points verified")
st.caption(" · ".join(meta))
if memo.get("fallback_reason"):
    st.caption(f"Claude was not used: {memo['fallback_reason']}")
if rejected:
    with st.expander(f"⚠️ {len(rejected)} point(s) removed by the grounding check"):
        for point in rejected:
            st.write(f"~~{point['text']}~~ — {'; '.join(point['problems'])}")
with st.expander("What do E# and F# mean?"):
    st.write(
        "E# ids point to the evidence ledger at the bottom of the page: each figure, "
        "the endpoint it came from and when. F# ids point to the Skeptic agent's findings. "
        "Before the memo is shown, every number in every point is checked against what "
        "that point cites; points that do not match are removed."
    )
    findings_list = memo.get("context", {}).get("findings", [])
    if findings_list:
        st.table(pd.DataFrame(findings_list)[["id", "kind", "text"]])

# --- Agent status row
st.markdown("### 🧠 Multi-Agent Orchestration")
cols = st.columns(4)
for index, (symbol_icon, agent_name, key, _) in enumerate(AGENT_CARDS):
    report = reports.get(key, {}) if key else {}
    status = (
        verdict.replace("_", " ") if key is None
        else pick(report, "status", "assessment") or "REPORTED"
    )
    with cols[index % 4]:
        st.markdown(
            f'<div class="agent"><div style="font-size:24px">{symbol_icon}</div>'
            f'<div class="agent-name">{agent_name}</div>'
            f'<div class="tag">{escape(str(status))}</div></div>',
            unsafe_allow_html=True,
        )
        st.write("")

# --- Market overview
ev = research.get("evidence", {})
st.markdown("### 📊 Market Overview")
c1, c2, c3, c4 = st.columns(4)
c1.metric("PRICE", money_short(findings.get("price_usd")), help=source_help(ev.get("price_usd"), ledger))
c2.metric("MARKET CAP", money_short(findings.get("market_cap_usd")), help=source_help(ev.get("market_cap_usd"), ledger))
c3.metric("FDV", money_short(findings.get("fdv_usd")), help=source_help(ev.get("fdv_usd"), ledger))
c4.metric("24H VOLUME", money_short(findings.get("volume_24h_usd")), help=source_help(ev.get("volume_24h_usd"), ledger))

# --- Risk
st.markdown("### 🛡️ Risk & Evidence")
left, right = st.columns([1, 1])

def authority_text(key):
    if not mint_info.get("ok"):
        return "Unknown"
    return "Active" if mint_info.get(key) else "Revoked"

with left.container(border=True):
    st.markdown("#### Security Agent")
    st.write(security.get("assessment") or "No assessment")
    st.write("Mint authority:", authority_text("mint_authority"))
    st.write("Freeze authority:", authority_text("freeze_authority"))
    if mint_info.get("ok"):
        st.write("Token program:", mint_info.get("token_program", "SPL Token"))
        if mint_info.get("extensions"):
            st.write("Extensions:", ", ".join(mint_info["extensions"]))
    info = outcome.get("token_info") or {}
    if info.get("gt_score") is not None:
        st.write("GeckoTerminal score:", f"{float(info['gt_score']):.1f} / 100")
    if info.get("is_honeypot"):
        st.write("Honeypot (CoinGecko):", info["is_honeypot"])
    if security.get("context"):
        st.info(security["context"])
    st.caption(security.get("warning", ""))

with right.container(border=True):
    st.markdown("#### Skeptic Agent")
    st.write(skeptic.get("status") or "No status")
    show_list("Warnings", skeptic.get("warnings", []))
    show_list("Evidence gaps", skeptic.get("evidence_gaps", []))
    show_list("Cross-checks passed", skeptic.get("cross_checks", []))
    if skeptic.get("notes"):
        show_list("Notes", skeptic["notes"])
    st.caption(skeptic.get("principle", ""))

# --- Holders
hev = holders.get("evidence", {})
st.markdown("### 👥 Holders")
h1, h2, h3, h4 = st.columns(4)
count = holders.get("holder_count")
h1.metric("HOLDERS", f"{int(count):,}" if count is not None else "No data", help=source_help(hev.get("holder_count"), ledger))
top10 = holders.get("top10_pct")
h2.metric("TOP 10 SHARE", f"{top10:.2f}%" if top10 is not None else "No data", help=source_help(hev.get("top10_pct"), ledger))
largest = holders.get("largest_holder_pct")
h3.metric("LARGEST HOLDER", f"{largest:.2f}%" if largest is not None else "No data", help=source_help(hev.get("largest_holder_pct"), ledger))
dev = holders.get("developer_pct")
h4.metric("DEVELOPER SHARE", f"{dev:.2f}%" if dev is not None else "No data", help=source_help(hev.get("developer_pct"), ledger))
if holders.get("rpc_top10_pct") is not None:
    st.caption(
        f"On-chain check: the 10 largest token accounts hold {holders['rpc_top10_pct']:.2f}% "
        "(token accounts, not owners; pool vaults included)."
    )
elif holders.get("rpc_error"):
    st.caption("On-chain holder check skipped: the public Solana RPC limits this call. Set SOLANA_RPC_URL to enable it.")
if holders.get("top_holders"):
    with st.expander("Top holders (CoinGecko)"):
        st.table(pd.DataFrame([
            {
                "rank": h.get("rank"),
                "address": short_address(h.get("address")),
                "label": h.get("label") or "",
                "share %": round(float(h.get("percentage") or 0), 3),
                "value": money_short(h.get("value")),
            }
            for h in holders["top_holders"]
        ]))
st.caption(holders.get("note", ""))

# --- Liquidity
lev = liquidity.get("evidence", {})
st.markdown("### 💧 Verified Liquidity")
l1, l2, l3, l4 = st.columns(4)
l1.metric("VERIFIED POOLS", liquidity.get("verified_pool_count", 0), help=source_help(lev.get("verified_pool_count"), ledger))
if liquidity.get("flagged_pools"):
    l2.metric("CLEAN RESERVES", money_short(liquidity.get("reserve_excluding_flagged_usd")), help=source_help(lev.get("reserve_excluding_flagged_usd"), ledger))
else:
    l2.metric("RESERVES", money_short(liquidity.get("total_reported_reserve_usd")), help=source_help(lev.get("total_reported_reserve_usd"), ledger))
l3.metric("24H POOL VOLUME", money_short(liquidity.get("total_volume_24h_usd")), help=source_help(lev.get("total_volume_24h_usd"), ledger))
share = liquidity.get("largest_pool_share_percent")
l4.metric("LARGEST POOL SHARE", f"{share:.1f}%" if share is not None else "No data", help=source_help(lev.get("largest_pool_share_percent"), ledger))
st.caption(liquidity.get("warning", ""))

for flagged in liquidity.get("flagged_pools", []):
    st.warning(
        f"Flagged pool: {flagged.get('name')} ({short_address(flagged.get('address'))}) — "
        + " ".join(flagged.get("reasons", []))
    )

for index, pool in enumerate(liquidity.get("pools", []), 1):
    pool_volume = pool.get("volume_usd")
    pool_volume = pool_volume.get("h24") if isinstance(pool_volume, dict) else None
    dex = dex_label(pool.get("dex"))
    title = f"Pool {index} — {pool.get('name', 'Pool')}"
    if dex:
        title += f" · {dex}"
    if pool_volume is not None:
        title += f" · Vol {money_short(pool_volume)}"
    with st.expander(title):
        st.write("Address:", pool.get("address", "Unknown"))
        if dex:
            st.write("DEX:", dex)
        st.write("24h volume:", money(pool_volume))
        st.write("Reserve:", money(pool.get("reserve_in_usd") or pool.get("reserve_usd")))
        st.write("Created:", pool.get("pool_created_at") or "Unknown")
        st.write("Contains this token:", "Verified")

# --- Evidence ledger
st.markdown("### 📋 Auditor & Evidence Ledger")
a1, a2, a3 = st.columns(3)
a1.write(f"**Sources:** {auditor.get('source', '')}")
a2.write(f"**Checked at:** {auditor.get('checked_at', '')}")
reviewed = auditor.get("agents_reviewed") or []
a3.write(f"**Reports reviewed:** {', '.join(n.replace(' Agent', '') for n in reviewed)}")
st.caption(auditor.get("evidence_policy", ""))
if ledger_items:
    st.dataframe(
        pd.DataFrame([
            {"id": item["id"], "figure": item["label"], "value": format_value(item),
             "source": item["source"], "recorded": item["recorded_at"]}
            for item in ledger_items
        ]),
        hide_index=True,
        width="stretch",
    )

st.caption("Data provided by [CoinGecko](https://www.coingecko.com/en/api) · on-chain checks via Solana RPC · memo by Claude when configured")
st.info(
    "NEXUS is a research and due-diligence tool. Its risk signals are not "
    "investment advice and not a guarantee of safety."
)
