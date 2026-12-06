import streamlit as st
from html import escape
from nexus_engine import (
    fetch_token_data,
    fetch_solana_mint_info,
    verify_pool_membership
)
from agents import ManagerAgent, short_address

st.set_page_config(
    page_title="NEXUS | Solana Intelligence",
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
        return f"${float(value):,.2f}"
    except (TypeError, ValueError):
        return "Veri yok"

def money_short(value):
    """Compact dollar amount for metric cards, so it fits on narrow screens."""
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "Veri yok"
    for limit, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(amount) >= limit:
            return f"${amount / limit:,.2f}{suffix}"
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
        st.caption("Bu kategoride kayıt bulunamadı.")
        return
    for item in values:
        st.write("•", item)

st.markdown("""
<div class="nexus-hero">
  <div class="nexus-logo">NEXUS</div>
  <div style="font-size:21px;font-weight:700;">
    Multi-Agent Intelligence for Solana
  </div>
  <div class="nexus-sub">
    Verify. Analyze. Challenge. Audit.
  </div>
  <div style="margin-top:15px;color:#55e6d0;">
    ● SYSTEM READY &nbsp;&nbsp; | &nbsp;&nbsp; SOLANA NETWORK
  </div>
</div>
""", unsafe_allow_html=True)

st.markdown("### 🔎 Token Investigation")
with st.form("investigation_form"):
    mint = st.text_input(
        "Solana Token Address",
        placeholder="Token mint adresini girin..."
    )
    submitted = st.form_submit_button(
        "🚀 START INVESTIGATION",
        use_container_width=True
    )

if submitted:
    if not mint.strip():
        st.warning("Önce bir Solana token adresi girin.")
    else:
        with st.spinner("NEXUS ajanları araştırmayı yürütüyor..."):
            result = fetch_token_data(mint.strip())

            if not result.get("ok"):
                st.error(result.get("error", "CoinGecko verisi alınamadı."))
                st.stop()

            mint_info = fetch_solana_mint_info(mint.strip())
            verified_pools = verify_pool_membership(
                mint.strip(), result.get("pools", [])
            )

            manager = ManagerAgent()
            reports = manager.investigate({
                "token": result.get("token", {}),
                "pools": verified_pools,
                "mint_info": mint_info,
                "mint": mint.strip()
            })

            st.session_state["nexus_result"] = result
            st.session_state["nexus_reports"] = reports
            st.session_state["nexus_mint"] = mint.strip()
            st.session_state["nexus_mint_info"] = mint_info

if "nexus_reports" not in st.session_state:
    st.markdown("### 🧠 Multi-Agent Orchestration")
    st.caption("Beş uzman ajan, Manager Agent koordinasyonunda birlikte çalışır.")
    cols = st.columns(5)
    agents = [
        ("🔎", "Research Agent", "CoinGecko piyasa verileri"),
        ("💧", "Liquidity Agent", "Havuz ve rezerv analizi"),
        ("🛡️", "Security Agent", "Solana güvenlik kontrolleri"),
        ("⚖️", "Skeptic Agent", "Çapraz sorgulama"),
        ("📋", "Auditor Agent", "Kaynak ve denetim izi")
    ]
    for col, (symbol, name, desc) in zip(cols, agents):
        with col:
            st.markdown(
                f'<div class="agent"><div style="font-size:25px">{symbol}</div>'
                f'<div class="agent-name">{name}</div>'
                f'<div class="agent-desc">{desc}</div>'
                f'<div class="tag">READY</div></div>',
                unsafe_allow_html=True
            )
    st.info("Analiz başlatmak için yukarıya bir token mint adresi girin.")
    st.stop()

reports = st.session_state["nexus_reports"]
result = st.session_state["nexus_result"]
token = result.get("token", {})
mint_info = st.session_state.get("nexus_mint_info", {})
research = reports.get("research", {})
liquidity = reports.get("liquidity", {})
security = reports.get("security", {})
skeptic = reports.get("skeptic", {})
auditor = reports.get("auditor", {})

st.markdown("---")
st.markdown("### 🧠 Multi-Agent Orchestration")
st.caption("Manager Agent koordinasyonunda uzman ajan raporları")

cols = st.columns(5)
agent_reports = [
    ("🔎", "Research Agent", research),
    ("💧", "Liquidity Agent", liquidity),
    ("🛡️", "Security Agent", security),
    ("⚖️", "Skeptic Agent", skeptic),
    ("📋", "Auditor Agent", auditor)
]
for col, (symbol, name, report) in zip(cols, agent_reports):
    with col:
        status = pick(report, "status", "assessment") or "RAPOR ALINDI"
        st.markdown(
            f'<div class="agent"><div style="font-size:24px">{symbol}</div>'
            f'<div class="agent-name">{name}</div>'
            f'<div class="tag">{escape(str(status))}</div></div>',
            unsafe_allow_html=True
        )

st.markdown("---")
st.markdown("### 📊 Investigation Overview")

name = pick(token, "name") or pick(research, "name") or "Unknown Token"
symbol = pick(token, "symbol") or pick(research, "symbol") or "—"
price = pick(research, "price_usd", "price") or pick(token, "price_usd")
market_cap = pick(research, "market_cap_usd", "market_cap") or pick(token, "market_cap_usd")
volume = pick(research.get("findings", {}), "volume_24h_usd")

st.markdown(f"**{escape(str(name))}** ({escape(str(symbol).upper())})")
c1, c2, c3, c4 = st.columns(4)
c1.metric("TOKEN", str(symbol).upper(), help=str(name))
c2.metric("PRICE", money(price))
c3.metric("MARKET CAP", money_short(market_cap), help=money(market_cap))
c4.metric("24H VOLUME", money_short(volume), help=money(volume))

st.markdown("### 🛡️ Risk & Evidence")
left, right = st.columns([1, 1])

with left.container(border=True):
    st.markdown("#### Security Assessment")
    st.write(pick(security, "assessment", "status") or "Değerlendirme raporu")
    st.write("Mint authority:", "Mevcut" if mint_info.get("mint_authority") else ("Devre dışı" if mint_info.get("ok") else "Bilinmiyor"))
    st.write("Freeze authority:", "Mevcut" if mint_info.get("freeze_authority") else ("Devre dışı" if mint_info.get("ok") else "Bilinmiyor"))
    if security.get("context"):
        st.info(security["context"])
    st.caption("Bu kontroller tam bir akıllı sözleşme denetimi değildir.")

with right.container(border=True):
    st.markdown("#### Skeptic Agent — Findings")
    st.write(pick(skeptic, "status", "assessment") or "Kanıt değerlendirmesi")
    show_list("Warnings", skeptic.get("warnings", []))
    show_list("Evidence Gaps", skeptic.get("evidence_gaps", []))
    if skeptic.get("notes"):
        show_list("Notes", skeptic["notes"])

st.markdown("### 💧 Verified Liquidity")
l1, l2, l3, l4 = st.columns(4)
l1.metric("Verified Pools", liquidity.get("verified_pool_count", 0))
if liquidity.get("flagged_pools"):
    l2.metric("Clean Reserves", money_short(liquidity.get("reserve_excluding_flagged_usd")), help=money(liquidity.get("reserve_excluding_flagged_usd")))
else:
    l2.metric("Reported Reserves", money_short(liquidity.get("total_reported_reserve_usd")), help=money(liquidity.get("total_reported_reserve_usd")))
l3.metric("24H Pool Volume", money_short(liquidity.get("total_volume_24h_usd")), help=money(liquidity.get("total_volume_24h_usd")))
share = liquidity.get("largest_pool_share_percent")
l4.metric("Largest Pool Share", f"%{share:.1f}" if share is not None else "Veri yok")

st.caption(
    liquidity.get(
        "warning",
        "Bildirilen rezervler, gerçekleşebilir işlem derinliğini garanti etmez."
    )
)

for flagged in liquidity.get("flagged_pools", []):
    st.warning(
        f"Flagged pool: {flagged.get('name')} ({short_address(flagged.get('address'))}) — "
        + " ".join(flagged.get("reasons", []))
    )
excl = liquidity.get("reserve_excluding_flagged_usd")
if liquidity.get("flagged_pools"):
    st.caption(
        "Unflagged-pool reserves: "
        + (money(excl) if excl is not None else "no unflagged pool")
        + f". Reported total including flagged pools: {money(liquidity.get('total_reported_reserve_usd'))}. "
        "Flags are heuristics, not proof."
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
        st.write("Adres:", pool.get("address", "Bilinmiyor"))
        if dex:
            st.write("DEX:", dex)
        st.write("24s hacim:", money(pool_volume))
        st.write("Rezerv:", money((pool.get("reserve_in_usd") or pool.get("reserve_usd"))))
        st.write("Token eşleşmesi:", "Doğrulandı")

st.markdown("### 📋 Auditor & Evidence Trail")
a1, a2 = st.columns(2)
with a1:
    st.write("Source:", auditor.get("source", "CoinGecko Onchain API"))
    st.write("Network:", auditor.get("network", "Solana"))
with a2:
    st.write("Checked at:", auditor.get("checked_at", "Zaman bilgisi yok"))
    reviewed = auditor.get("agents_reviewed") or []
    st.write(
        "Agent reports reviewed:",
        f"{len(reviewed)} ({', '.join(name.replace(' Agent', '') for name in reviewed)})"
        if reviewed else auditor.get("agents_reviewed_count", "—")
    )

st.caption("Data by CoinGecko API (Onchain) · Solana RPC for mint authorities")

st.info(
    "NEXUS bir araştırma ve durum tespit aracıdır. "
    "Risk göstergeleri yatırım tavsiyesi veya güvenlik garantisi değildir."
)
