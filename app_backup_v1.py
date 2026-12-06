import streamlit as st
from nexus_engine import fetch_token_data
from agents import ManagerAgent

st.set_page_config(
    page_title="NEXUS | AI Intelligence",
    page_icon="🧠",
    layout="wide"
)

st.title("🧠 NEXUS")
st.caption("Multi-Agent Intelligence for Solana Token Due Diligence")

st.markdown("""
Five specialist agents. One intelligent manager.
Evidence before assumptions.
""")

manager = ManagerAgent()

with st.sidebar:
    st.header("NEXUS SYSTEM")
    st.success("Manager Agent: Online")
    st.write("Research Agent: Ready")
    st.write("Liquidity Agent: Ready")
    st.write("Security Agent: Ready")
    st.write("Skeptic Agent: Ready")
    st.write("Auditor Agent: Ready")

    st.divider()
    st.caption("Data provider: CoinGecko")
    st.caption("Blockchain: Solana")

st.subheader("Token Investigation")

mint = st.text_input(
    "Solana Token Mint Address",
    placeholder="Enter token mint address"
)

if st.button("🚀 Start Investigation", type="primary"):
    if not mint.strip():
        st.warning("Please enter a token address.")
    else:
        with st.spinner("Manager Agent is collecting evidence..."):
            result = fetch_token_data(mint.strip())

        if not result["ok"]:
            st.error(result["error"])
            st.info(
                "Set COINGECKO_API_KEY in Codespaces Secrets "
                "before running a live investigation."
            )
        else:
            with st.spinner("Specialist agents are investigating..."):
                reports = manager.investigate({
                    "token": result["token"],
                    "pools": result["pools"]
                })

            st.success("Investigation completed.")

            research = reports["research"]["findings"]

            st.subheader("Token Overview")
            c1, c2, c3 = st.columns(3)
            c1.metric("Token", research.get("name") or "Unavailable")
            c2.metric("Symbol", research.get("symbol") or "Unavailable")
            c3.metric(
                "Price (USD)",
                research.get("price_usd") or "Unavailable"
            )

            st.subheader("Agent Reports")

            labels = {
                "research": "Research Agent",
                "liquidity": "Liquidity Agent",
                "security": "Security Agent",
                "skeptic": "Skeptic Agent",
                "auditor": "Auditor Agent"
            }

            for key, label in labels.items():
                with st.expander(label, expanded=True):
                    st.json(reports[key])

            st.subheader("Manager Summary")
            warnings = reports["skeptic"]["warnings"]

            if warnings:
                st.warning("Review required")
                for warning in warnings:
                    st.write(f"- {warning}")
            else:
                st.success("No basic data gaps detected.")

            st.caption(
                "Data availability checks are not proof of token safety. "
                "This report is not financial advice."
            )

st.divider()
st.caption("NEXUS | Multi-Agent Intelligence | Development Version")
