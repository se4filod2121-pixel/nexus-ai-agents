import os
from html import escape

import pandas as pd
import streamlit as st

from agents import short_address
from evidence import format_value
from i18n import LANGUAGES, translator
from memo import write_memo
from nexus_engine import fetch_new_pools
from pipeline import investigate
import radar_view
import tracing
import wallet_view
import ui

tracing.init("app")  # no-op unless SENTRY_DSN is set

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
.block-container {padding-top: 1.2rem; max-width: 1700px;}
/* Captions: brighter than Streamlit's default 60% text, for small screens and video. */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {color: #aebdd9 !important; opacity: 1;}
/* Filter pills wrap onto a second line on narrow screens instead of scrolling. */
.st-key-radar_verdicts [data-testid="stButtonGroup"] > div,
.st-key-radar_source [data-testid="stButtonGroup"] > div {flex-wrap: wrap; overflow-x: visible; row-gap: 6px;}
h1, h2, h3 {color: #f1f5ff;}
p, label, span {color: #c5d2ed;}
.nexus-hero {
    padding: 14px 22px;
    display: flex; align-items: center; gap: 26px; flex-wrap: wrap;
    border: 1px solid #244b82;
    border-radius: 20px;
    background: linear-gradient(120deg,#111b35,#10152b 60%,#102b49);
    margin-bottom: 14px;
}
.nexus-hero-text {flex: 1; min-width: 260px;}
.nexus-logo {
    font-size: 38px;
    font-weight: 900;
    letter-spacing: 5px;
    background: linear-gradient(90deg,#8b5cf6,#22d3ee);
    -webkit-background-clip: text;
    color: transparent;
}
.nexus-sub {color:#a9bddf;font-size:15px;}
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
.agent-desc {font-size:13px;color:#b4c4e0;margin-top:7px;}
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
.small-muted {color:#aebdd9;font-size:13px;}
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
.stat-strip {display:flex; flex-wrap:wrap; gap:10px; margin:4px 0 14px 0;}
.stat {
    flex:1 1 150px; border:1px solid #22324f; border-radius:12px;
    padding:10px 14px; background:#0d1830;
}
.stat-value {font-size:26px; font-weight:800; line-height:1.1;}
.stat-label {font-size:12.5px; letter-spacing:.5px; color:#b4c4e0; margin-top:4px;}
.cite {
    display:inline-block; font-size:11px; padding:1px 6px; margin-left:4px;
    border-radius:8px; border:1px solid #2d5a8c; color:#8fc3ff; background:#0d2036;
}
</style>
""", unsafe_allow_html=True)
st.markdown(f"<style>{ui.CSS}</style>", unsafe_allow_html=True)

# --- Language: ?lang=tr in the URL opens the Turkish page directly.
if "lang" not in st.session_state:
    st.session_state["lang"] = "tr" if st.query_params.get("lang") == "tr" else "en"
_, lang_col = st.columns([3, 1])
lang = lang_col.radio(
    "Language / Dil", list(LANGUAGES), format_func=LANGUAGES.get,
    key="lang", horizontal=True, label_visibility="collapsed",
)
st.query_params["lang"] = lang
t = translator(lang)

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
    st.markdown(f"#### {t(title)}")
    if not values:
        st.caption(t("Nothing in this category."))
        return
    for item in values:
        st.write("•", t(item))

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

@st.cache_data(ttl=120, show_spinner=False)
def cached_memo(mint, language):
    """Memo written by Claude in the chosen language (same reports as above)."""
    return write_memo(cached_investigation(mint)["reports"], language)

st.markdown(f"""
<div class="nexus-hero">
  <div class="nexus-logo">NEXUS</div>
  <div class="nexus-hero-text">
    <div style="font-size:19px;font-weight:700;">
      {t("A grounded due-diligence agent for Solana tokens")}
      <span style="font-size:12px;font-weight:600;color:#55e6d0;margin-left:10px;white-space:nowrap;">● {t("SYSTEM READY")} · {t("SOLANA MAINNET")}</span>
    </div>
    <div class="nexus-sub">
      {t("Eight agents collect, cross-check and challenge CoinGecko, Solana and Jupiter data, test whether the token can be sold, then write a memo in which every number is traced to its source.")}
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

# --- Two views: the scout's radar over new pools, and one token in depth.
VIEWS = {"radar": "📡 Radar", "investigate": "🔎 Investigate", "wallet": "👛 Wallet"}
if "view" not in st.session_state:
    st.session_state["view"] = st.query_params.get("view") if st.query_params.get("view") in VIEWS else "radar"
    # Shareable links: ?mint=<token> opens that investigation, ?wallet=<address> that wallet check.
    if st.query_params.get("mint"):
        st.session_state.update(view="investigate", mint_input=st.query_params["mint"].strip(), run_now=True)
    elif st.query_params.get("wallet"):
        st.session_state.update(view="wallet", wallet_owner=st.query_params["wallet"].strip(),
                                wallet_input=st.query_params["wallet"].strip())

def open_investigation(mint):
    st.session_state["mint_input"] = mint
    st.session_state["run_now"] = True
    st.session_state["view"] = "investigate"

view = st.segmented_control(
    "View", list(VIEWS), format_func=lambda v: t(VIEWS[v]), key="view",
    label_visibility="collapsed", width="stretch",
) or "radar"
for param, owner_view in (("mint", "investigate"), ("wallet", "wallet")):
    if view != owner_view and param in st.query_params:
        del st.query_params[param]
if view in ("radar", "wallet"):
    (radar_view if view == "radar" else wallet_view).render(t, money_short, open_investigation)
    st.caption(
        f"{t('Data provided by')} [CoinGecko](https://www.coingecko.com/en/api) · "
        f"{t('on-chain checks via Solana RPC')} · {t('memo by Claude when configured')}"
    )
    st.stop()

if "mint_input" not in st.session_state:
    st.session_state["mint_input"] = ""
has_report = "nexus" in st.session_state or st.session_state.get("run_now")
if has_report:
    input_box = st.expander(f"🔎 {t('Investigate another token')}")
else:
    st.markdown(f"### 🔎 {t('Token Investigation')}")
    input_box = st.container()
input_box.__enter__()

example_cols = st.columns(len(EXAMPLES) + 1)
for col, (label, address) in zip(example_cols, EXAMPLES.items()):
    if col.button(label, width="stretch"):
        st.session_state["mint_input"] = address
        st.session_state["run_now"] = True
if example_cols[-1].button(t("🆕 Newest Solana pool"), width="stretch"):
    newest = fetch_new_pools(limit=1)
    if newest:
        st.session_state["mint_input"] = newest[0]["token"]
        st.session_state["run_now"] = True
    else:
        st.warning(t("Could not load new pools from CoinGecko."))

with st.form("investigation_form"):
    mint = st.text_input(
        t("Solana token mint address"),
        key="mint_input",
        placeholder=t("Paste a token mint address, or pick an example above"),
    )
    submitted = st.form_submit_button(t("🚀 START INVESTIGATION"), width="stretch")
input_box.__exit__(None, None, None)

if submitted or st.session_state.pop("run_now", False):
    if not mint.strip():
        st.warning(t("Enter a Solana token address first."))
    else:
        with st.spinner(t("NEXUS agents are investigating...")):
            outcome = cached_investigation(mint.strip())
        if not outcome.get("ok"):
            st.error(t(outcome.get("error")))
            st.stop()
        st.session_state["nexus"] = outcome
        st.query_params["mint"] = mint.strip()

AGENT_CARDS = [
    ("🔎", "Research Agent", "research", "Price, market cap and volume"),
    ("💧", "Liquidity Agent", "liquidity", "Pools by volume, reserve sanity"),
    ("🛡️", "Security Agent", "security", "Authorities, Token-2022, honeypot"),
    ("👥", "Holder Agent", "holders", "Concentration and holder count"),
    ("⚖️", "Skeptic Agent", "skeptic", "Cross-checks CoinGecko vs chain"),
    ("📋", "Auditor Agent", "auditor", "Evidence trail"),
    ("🚪", "Exit Agent", "exit", "Can you sell? Jupiter quotes"),
    ("📝", "Memo Agent", None, "Cited memo, numbers verified"),
]

if "nexus" not in st.session_state:
    st.markdown(f"### 🧠 {t('Multi-Agent Orchestration')}")
    st.caption(t("A Manager agent runs eight specialists on every investigation."))
    cols = st.columns(4)
    for index, (symbol, name, _, desc) in enumerate(AGENT_CARDS):
        with cols[index % 4]:
            st.markdown(
                f'<div class="agent"><div style="font-size:25px">{symbol}</div>'
                f'<div class="agent-name">{t(name)}</div>'
                f'<div class="agent-desc">{t(desc)}</div>'
                f'<div class="tag">{t("READY")}</div></div>',
                unsafe_allow_html=True,
            )
            st.write("")
    st.info(t("Pick an example or paste a token mint address to start."))
    st.caption(f"{t('Data provided by')} [CoinGecko](https://www.coingecko.com/en/api) · {t('on-chain checks via Solana RPC')}")
    st.stop()

outcome = st.session_state["nexus"]
reports = outcome["reports"]
memo = outcome.get("memo") or {}
if lang != "en" and os.getenv("ANTHROPIC_API_KEY", "").strip():
    memo = cached_memo(reports.get("research", {}).get("findings", {}).get("address") or "", lang) or memo
# Claude can write the memo in the chosen language; the rule-based memo is
# English and is translated for display.
mt = t if memo.get("language", "en") == "en" else (lambda text: text)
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

st.markdown("")
name = findings.get("name") or t("Unknown token")
symbol = str(findings.get("symbol") or "—").upper()
st.markdown(f"## {escape(str(name))} ({escape(symbol)})")
st.caption(f"Mint `{findings.get('address') or ''}`")
with st.popover(f"🔗 {t('Share this report')}"):
    base = (st.context.url or "").split("?")[0]
    st.code(f"{base}?mint={findings.get('address') or ''}" + ("&lang=tr" if lang == "tr" else ""), language=None)
    st.caption(t("Anyone with the link sees a fresh investigation of this token."))

# --- Memo first: the answer, then the evidence behind it.
verdict = memo.get("verdict", "INSUFFICIENT_DATA")
st.markdown(
    f'<div class="verdict verdict-{escape(verdict)}">'
    f'<div class="verdict-label">📝 {t("MEMO AGENT")} · {escape(t(verdict.replace("_", " ")))}</div>'
    f'<div class="verdict-headline">{escape(mt(memo.get("headline", "")))}</div></div>',
    unsafe_allow_html=True,
)
for point in memo.get("points", []):
    chips = "".join(cite(c) for c in point.get("citations", []))
    st.markdown(f"- {escape(mt(point['text']))} {chips}", unsafe_allow_html=True)

score = memo.get("grounding_score")
rejected = memo.get("rejected_points", [])
meta = [f"{t('Written by')} {t(memo.get('author', 'unknown'))}"]
if score is not None:
    verified_count = len(memo.get("points", []))
    meta.append(f"{t('grounding check')}: {verified_count} {t('of')} {verified_count + len(rejected)} {t('points verified')}")
st.caption(" · ".join(meta))
if memo.get("fallback_reason"):
    st.caption(f"{t('Claude was not used')}: {t(memo['fallback_reason'])}")
if rejected:
    with st.expander(f"⚠️ {len(rejected)} {t('point(s) removed by the grounding check')}"):
        for point in rejected:
            st.write(f"~~{mt(point['text'])}~~ — {'; '.join(t(p) for p in point['problems'])}")
with st.expander(t("What do E# and F# mean?")):
    st.write(t(
        "E# ids point to the evidence ledger at the bottom of the page: each figure, "
        "the endpoint it came from and when. F# ids point to the Skeptic agent's findings. "
        "Before the memo is shown, every number in every point is checked against what "
        "that point cites; points that do not match are removed."
    ))
    findings_list = memo.get("context", {}).get("findings", [])
    if findings_list:
        st.table(pd.DataFrame([
            {"id": f["id"], t("kind"): t(f["kind"]), t("text"): t(f["text"])}
            for f in findings_list
        ]))

# --- Risk score and exit test: the two answers a trader wants first.
risk_col, exit_col = st.columns([1, 1.25])
with risk_col:
    st.markdown(ui.risk_card(reports.get("risk"), t, ui.finding_ids(memo)), unsafe_allow_html=True)
with exit_col.container(border=True):
    exit_report = reports.get("exit", {})
    st.markdown(f"**🚪 {t('Can you get out?')}** · {t(exit_report.get('status', 'NOT TESTED'))}")
    if exit_report.get("quotes"):
        st.markdown(ui.exit_table(exit_report, t, money_short), unsafe_allow_html=True)
        st.caption(t("Live Jupiter quotes for selling the token into a stablecoin, sized at the CoinGecko price. Loss = price impact, fees and any gap between the two prices."))
    else:
        st.caption(t(exit_report.get("error") or "Exit test not run."))

# --- Agent status row
st.markdown(f"### 🧠 {t('Multi-Agent Orchestration')}")
cols = st.columns(4)
for index, (symbol_icon, agent_name, key, _) in enumerate(AGENT_CARDS):
    report = reports.get(key, {}) if key else {}
    status = (
        verdict.replace("_", " ") if key is None
        else pick(report, "status", "assessment") or "REPORTED"
    )
    status = t(str(status))
    with cols[index % 4]:
        st.markdown(
            f'<div class="agent"><div style="font-size:24px">{symbol_icon}</div>'
            f'<div class="agent-name">{t(agent_name)}</div>'
            f'<div class="tag">{escape(str(status))}</div></div>',
            unsafe_allow_html=True,
        )
        st.write("")

# --- Market overview
ev = research.get("evidence", {})
st.markdown(f"### 📊 {t('Market Overview')}")
c1, c2, c3, c4 = st.columns(4)
c1.metric(t("PRICE"), money_short(findings.get("price_usd")), help=source_help(ev.get("price_usd"), ledger))
c2.metric(t("MARKET CAP"), money_short(findings.get("market_cap_usd")), help=source_help(ev.get("market_cap_usd"), ledger))
c3.metric(t("FDV"), money_short(findings.get("fdv_usd")), help=source_help(ev.get("fdv_usd"), ledger))
c4.metric(t("24H VOLUME"), money_short(findings.get("volume_24h_usd")), help=source_help(ev.get("volume_24h_usd"), ledger))

history = research.get("history") or {}
if history.get("ok"):
    st.markdown(f"#### 📈 {t('Price history')}")
    def pct(value):
        return f"{value:+.2f}%" if value is not None else t("No data")
    p1, p2, p3, p4 = st.columns(4)
    p1.metric(t("7D CHANGE"), pct(history.get("change_7d_pct")), help=source_help(ev.get("change_7d_pct"), ledger))
    p2.metric(t("30D CHANGE"), pct(history.get("change_30d_pct")), help=source_help(ev.get("change_30d_pct"), ledger))
    p3.metric(t("FROM 30D HIGH"), pct(history.get("drawdown_pct")), help=source_help(ev.get("drawdown_pct"), ledger))
    p4.metric(t("DAYS OF HISTORY"), history.get("days"), help=source_help(ev.get("history_days"), ledger))
    chart = pd.DataFrame(
        [(pd.to_datetime(ts, unit="s"), close) for ts, close in history["closes"]],
        columns=["date", "USD"],
    ).set_index("date")
    st.line_chart(chart, height=220, color="#55e6d0")
    st.caption(t("Daily close in the main verified pool (CoinGecko OHLCV)."))

# --- Risk
st.markdown(f"### 🛡️ {t('Risk & Evidence')}")
left, right = st.columns([1, 1])

def authority_text(key):
    if not mint_info.get("ok"):
        return t("Unknown")
    return t("Active") if mint_info.get(key) else t("Revoked")

with left.container(border=True):
    st.markdown(f"#### {t('Security Agent')}")
    st.write(t(security.get("assessment") or "No assessment"))
    st.write(t("Mint authority:"), authority_text("mint_authority"))
    st.write(t("Freeze authority:"), authority_text("freeze_authority"))
    if mint_info.get("ok"):
        st.write(t("Token program:"), mint_info.get("token_program", "SPL Token"))
        if mint_info.get("extensions"):
            st.write(t("Extensions:"), ", ".join(mint_info["extensions"]))
    info = outcome.get("token_info") or {}
    if info.get("gt_score") is not None:
        st.write(t("GeckoTerminal score:"), f"{float(info['gt_score']):.1f} / 100")
    if info.get("is_honeypot"):
        st.write(t("Honeypot (CoinGecko):"), t(info["is_honeypot"]))
    if security.get("context"):
        st.info(t(security["context"]))
    st.caption(t(security.get("warning", "")))

with right.container(border=True):
    st.markdown(f"#### {t('Skeptic Agent')}")
    st.write(t(skeptic.get("status") or "No status"))
    show_list("Warnings", skeptic.get("warnings", []))
    show_list("Evidence gaps", skeptic.get("evidence_gaps", []))
    show_list("Cross-checks passed", skeptic.get("cross_checks", []))
    if skeptic.get("notes"):
        show_list("Notes", skeptic["notes"])
    st.caption(t(skeptic.get("principle", "")))

# --- Holders
hev = holders.get("evidence", {})
st.markdown(f"### 👥 {t('Holders')}")
h1, h2, h3, h4 = st.columns(4)
count = holders.get("holder_count")
h1.metric(t("HOLDERS"), f"{int(count):,}" if count is not None else t("No data"), help=source_help(hev.get("holder_count"), ledger))
top10 = holders.get("top10_pct")
h2.metric(t("TOP 10 SHARE"), f"{top10:.2f}%" if top10 is not None else t("No data"), help=source_help(hev.get("top10_pct"), ledger))
largest = holders.get("largest_holder_pct")
h3.metric(t("LARGEST HOLDER"), f"{largest:.2f}%" if largest is not None else t("No data"), help=source_help(hev.get("largest_holder_pct"), ledger))
dev = holders.get("developer_pct")
h4.metric(t("DEVELOPER SHARE"), f"{dev:.2f}%" if dev is not None else t("No data"), help=source_help(hev.get("developer_pct"), ledger))
if holders.get("rpc_top10_pct") is not None:
    st.caption(
        f"Zincir üstü kontrol: en büyük 10 token hesabı {holders['rpc_top10_pct']:.2f}% tutuyor "
        "(sahipler değil token hesapları; havuz kasaları dahil)." if lang == "tr" else
        f"On-chain check: the 10 largest token accounts hold {holders['rpc_top10_pct']:.2f}% "
        "(token accounts, not owners; pool vaults included)."
    )
elif holders.get("rpc_error"):
    st.caption(t("On-chain holder check skipped: the public Solana RPC limits this call. Set SOLANA_RPC_URL to enable it."))
if holders.get("top_holders"):
    with st.expander(t("Top holders (CoinGecko)")):
        st.table(pd.DataFrame([
            {
                t("rank"): h.get("rank"),
                t("address"): short_address(h.get("address")),
                t("label"): h.get("label") or "",
                t("share %"): round(float(h.get("percentage") or 0), 3),
                t("value"): money_short(h.get("value")),
            }
            for h in holders["top_holders"]
        ]))
st.caption(t(holders.get("note", "")))

# --- Liquidity
lev = liquidity.get("evidence", {})
st.markdown(f"### 💧 {t('Verified Liquidity')}")
l1, l2, l3, l4 = st.columns(4)
l1.metric(t("VERIFIED POOLS"), liquidity.get("verified_pool_count", 0), help=source_help(lev.get("verified_pool_count"), ledger))
if liquidity.get("flagged_pools"):
    l2.metric(t("CLEAN RESERVES"), money_short(liquidity.get("reserve_excluding_flagged_usd")), help=source_help(lev.get("reserve_excluding_flagged_usd"), ledger))
else:
    l2.metric(t("RESERVES"), money_short(liquidity.get("total_reported_reserve_usd")), help=source_help(lev.get("total_reported_reserve_usd"), ledger))
l3.metric(t("24H POOL VOLUME"), money_short(liquidity.get("total_volume_24h_usd")), help=source_help(lev.get("total_volume_24h_usd"), ledger))
share = liquidity.get("largest_pool_share_percent")
l4.metric(t("LARGEST POOL SHARE"), f"{share:.1f}%" if share is not None else t("No data"), help=source_help(lev.get("largest_pool_share_percent"), ledger))
st.caption(t(liquidity.get("warning", "")))

for flagged in liquidity.get("flagged_pools", []):
    st.warning(
        f"{t('Flagged pool')}: {flagged.get('name')} ({short_address(flagged.get('address'))}) — "
        + " ".join(t(reason) for reason in flagged.get("reasons", []))
    )

for index, pool in enumerate(liquidity.get("pools", []), 1):
    pool_volume = pool.get("volume_usd")
    pool_volume = pool_volume.get("h24") if isinstance(pool_volume, dict) else None
    dex = dex_label(pool.get("dex"))
    title = f"{t('Pool')} {index} — {pool.get('name', 'Pool')}"
    if dex:
        title += f" · {dex}"
    if pool_volume is not None:
        title += f" · {t('Vol')} {money_short(pool_volume)}"
    with st.expander(title):
        st.write(t("Address:"), pool.get("address", t("Unknown")))
        if dex:
            st.write("DEX:", dex)
        st.write(t("24h volume:"), t(money(pool_volume)))
        st.write(t("Reserve:"), t(money(pool.get("reserve_in_usd") or pool.get("reserve_usd"))))
        st.write(t("Created:"), pool.get("pool_created_at") or t("Unknown"))
        st.write(t("Contains this token:"), t("Verified"))

# --- Evidence ledger
st.markdown(f"### 📋 {t('Auditor & Evidence Ledger')}")
a1, a2, a3 = st.columns(3)
a1.write(f"**{t('Sources:')}** {auditor.get('source', '')}")
a2.write(f"**{t('Checked at:')}** {auditor.get('checked_at', '')}")
reviewed = auditor.get("agents_reviewed") or []
a3.write(f"**{t('Reports reviewed:')}** {', '.join(t(n.replace(' Agent', '')) for n in reviewed)}")
st.caption(t(auditor.get("evidence_policy", "")))
if ledger_items:
    st.dataframe(
        pd.DataFrame([
            {"id": item["id"], t("figure"): t(item["label"]), t("value"): t(format_value(item)),
             t("source"): item["source"], t("recorded"): item["recorded_at"]}
            for item in ledger_items
        ]),
        hide_index=True,
        width="stretch",
    )

st.caption(
    f"{t('Data provided by')} [CoinGecko](https://www.coingecko.com/en/api) · "
    f"{t('on-chain checks via Solana RPC')} · {t('memo by Claude when configured')}"
)
st.info(t(
    "NEXUS is a research and due-diligence tool. Its risk signals are not "
    "investment advice and not a guarantee of safety."
))
