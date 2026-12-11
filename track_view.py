"""Track record card on the radar: what happened to the tokens NEXUS flagged."""
from datetime import datetime

import pandas as pd
import streamlit as st

import track

OUTCOME_ICON = {"COLLAPSED": "💀", "FELL": "📉", "STUCK": "🔒", "HELD": "✅"}


def _pct(value):
    return "—" if value is None else f"{value:.0f}%"


def render(t):
    snapshots, outcomes = track.load_snapshots(), track.load_outcomes()
    if not snapshots:
        return
    s = track.summary(outcomes, snapshots)
    since = datetime.fromisoformat(s["first_scan"]).strftime("%d %b %H:%M UTC")
    with st.container(border=True):
        st.markdown(f"**📈 {t('Track record')}** · {t('did the radar get it right?')}")
        if not outcomes:
            st.caption(t("The scout has saved what it said about {n} tokens since {since}. Each is checked again 24 hours after it was flagged; the first results appear here then.").format(
                n=s["tracked"], since=since))
            return
        flagged, others = s["flagged"], s["others"]
        cols = st.columns(4)
        cols[0].metric(t("Flagged HIGH or CRITICAL"), flagged["tokens"])
        bad_help = t("Within about 24 hours: collapsed (price or liquidity down 90% or more, delisted or no longer sellable), fell 50% or more, or still had no sell route.")
        cols[1].metric(t("lost ≥50% or unsellable"), _pct(flagged["bad_pct"]), help=bad_help)
        cols[2].metric(t("Scored LOW or ELEVATED"), others["tokens"])
        cols[3].metric(t("lost ≥50% or unsellable"), _pct(others["bad_pct"]), help=bad_help)
        def breakdown(group):
            median = group["median_price_change_pct"]
            return t("{c} collapsed, {f} fell 50%+, {s} still unsellable, {h} held; median price change of sellable tokens {m}").format(
                c=group["collapsed"], f=group["fell"], s=group["stuck"], h=group["held"],
                m="—" if median is None else f"{median:+.0f}%")
        st.caption(f"🔴 {t('HIGH/CRITICAL')}: {breakdown(flagged)}  \n🟢 {t('LOW/ELEVATED')}: {breakdown(others)}")
        st.caption(t("{checked} tokens checked again about 24 hours after the scout flagged them, {waiting} still waiting. Tracking since {since}. Few tokens so far: read it as a sign, not a statistic.").format(
            checked=s["checked"], waiting=s["waiting"], since=since))
        with st.expander(t("Every follow-up")):
            rows = sorted(outcomes, key=lambda o: o["checked_at"], reverse=True)
            st.dataframe(pd.DataFrame({
                t("Token"): [o["symbol"] for o in rows],
                t("Flagged"): [f"{o['band'] or '—'} ({o['score'] if o['score'] is not None else '—'})" for o in rows],
                t("Outcome"): [f"{OUTCOME_ICON[o['outcome']]} {t(o['outcome'])}" for o in rows],
                t("Price change"): ["—" if o["price_change_pct"] is None else f"{o['price_change_pct']:+.0f}%" for o in rows],
                t("Why"): [t(o["reason"]) for o in rows],
                t("Hours later"): [o["hours_later"] for o in rows],
                "Mint": [o["mint"] for o in rows],
            }), hide_index=True, width="stretch")
            st.caption(t("Prices and liquidity from CoinGecko, sell route from Jupiter, at scan time and again at follow-up. Raw data: docs/track/ in the repository."))
        st.caption(t("Every call is committed to the public repository by the scout bot, with a timestamp, before its follow-up:") +
                   " [" + t("snapshot history") + "](https://github.com/se4filod2121-pixel/nexus-ai-agents/commits/main/docs/track/snapshots)")
