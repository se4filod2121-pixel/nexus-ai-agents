import streamlit as st
from datetime import datetime, timezone

st.set_page_config(
    page_title="NEXUS | Multi-Agent Intelligence",
    page_icon="🧠",
    layout="wide"
)

st.title("🧠 NEXUS")
st.caption("Multi-Agent Intelligence for Solana Token Due Diligence")

st.info("NEXUS görev koordinasyon sistemi başlatıldı.")

token = st.text_input(
    "Solana Token Mint Address",
    placeholder="Solana token adresini girin"
)

if st.button("🚀 Start Investigation", type="primary"):
    if not token.strip():
        st.warning("Lütfen bir token adresi girin.")
    else:
        agents = [
            ("Research Agent", "Token araştırması"),
            ("Liquidity Agent", "Likidite değerlendirmesi"),
            ("Security Agent", "Güvenlik göstergeleri"),
            ("Skeptic Agent", "Bulguların sorgulanması"),
            ("Auditor Agent", "Kanıt kontrolü")
        ]

        st.subheader("Manager Agent")
        st.write("Görev uzman ajanlara dağıtılıyor.")

        for name, task in agents:
            with st.status(f"{name}: {task}", expanded=True) as status:
                st.write(f"Görev kuyruğa alındı: {token}")
                status.update(
                    label=f"{name}: Hazır",
                    state="complete"
                )

        st.success("İlk görev dağıtım testi tamamlandı.")
        st.caption(
            "Bu sürüm görev akışını test eder; henüz "
            "gerçek piyasa analizi veya güvenlik doğrulaması yapmaz."
        )

st.divider()
st.caption(
    "NEXUS | Evidence over assumptions | "
    + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
)
