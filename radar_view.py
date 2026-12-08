"""Radar: the scout's live screening queue inside the app.

The scout investigates the newest and trending Solana pools on its own; this
view ranks them, plots them on a liquidity-vs-activity map and shows the
memo of the selected token. Every figure comes from the same investigation
as the full page, so it carries the same evidence ids.
"""
import math
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from agents import short_address
from scout import scout
import track_view
import ui

SHORT = {"HIGH_RISK": "HIGH", "REVIEW_REQUIRED": "REVIEW", "INSUFFICIENT_DATA": "NO DATA", "LOW_RISK_SIGNALS": "LOW"}
VERDICT_STYLE = {
    "HIGH_RISK": ("🔴", "#ff5d73", "HIGH RISK"),
    "REVIEW_REQUIRED": ("🟠", "#f5b544", "REVIEW REQUIRED"),
    "INSUFFICIENT_DATA": ("⚪", "#8a97ad", "INSUFFICIENT DATA"),
    "LOW_RISK_SIGNALS": ("🟢", "#3ddc97", "LOW RISK SIGNALS"),
}


RADAR_PER_SOURCE = 15  # newest + trending pools: up to 30 tokens per scan


@st.cache_data(ttl=300, show_spinner=False)
def scan(limit):
    """New and trending pools, investigated in parallel; cached for 5 minutes."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        new, trending = pool.map(lambda source: scout(limit, source, workers=4), ("new", "trending"))
    results = new + trending
    seen, unique = set(), []
    for result in results:
        if result["pool"]["token"] not in seen:
            seen.add(result["pool"]["token"])
            unique.append(result)
    return unique


def _row(result):
    reports = result["reports"]
    findings = reports.get("research", {}).get("findings", {})
    liquidity = reports.get("liquidity", {})
    history = reports.get("research", {}).get("history") or {}
    skeptic = reports.get("skeptic", {})
    memo = result.get("memo") or {}
    risk = reports.get("risk") or {}
    quotes = (reports.get("exit") or {}).get("quotes") or []
    quote = next((q for q in quotes if q["size_usd"] == 1_000), quotes[0] if quotes else None)
    reserve = liquidity.get("reserve_excluding_flagged_usd") or liquidity.get("total_reported_reserve_usd")
    volume = liquidity.get("total_volume_24h_usd")
    age_days = liquidity.get("oldest_pool_age_days")
    return {
        "mint": result["pool"]["token"],
        "symbol": str(findings.get("symbol") or "?").upper()[:12],
        "name": findings.get("name") or result["pool"].get("name"),
        "verdict": memo.get("verdict", "INSUFFICIENT_DATA"),
        "reserve": reserve,
        "volume": volume,
        "turnover": (volume / reserve) if reserve and volume else None,
        "age_days": age_days,
        "change_7d": history.get("change_7d_pct"),
        "warnings": len(skeptic.get("warnings", [])),
        "grounding": memo.get("grounding_score"),
        "score": risk.get("score"),
        "band": risk.get("band"),
        "exit_loss": None if not quote or quote.get("error") else quote.get("loss_pct"),
        "no_route": bool(quote and quote.get("error")),
        "source": result.get("source", "new"),
    }


def _age(days, t):
    if days is None:
        return "—"
    if days < 1 / 24:
        return f"{max(1, round(days * 1440))}m"
    if days < 1:
        return f"{days * 24:.0f}h"
    return f"{days:.0f}d"


BAND_ICON = {"CRITICAL": "🔴", "HIGH": "🔴", "ELEVATED": "🟠", "LOW": "🟢"}


def _preview_last_run(slot, t):
    """The latest scout snapshot from docs/track/, as a compact table."""
    import json
    from datetime import datetime
    from track import SNAPSHOT_DIR
    files = sorted(SNAPSHOT_DIR.glob("*.json"))
    if not files:
        return
    latest = files[-1].name[:15]  # one run = the new and trending files of the same minute
    rows = [row for path in files if path.name.startswith(latest)
            for row in json.loads(path.read_text(encoding="utf-8"))]
    if not rows:
        return
    rows.sort(key=lambda r: -(r.get("score") or 0))
    when = datetime.fromisoformat(rows[0]["scanned_at"]).strftime("%d %b %H:%M UTC")
    with slot.container(border=True):
        st.markdown(f"**{t('Latest scout run')}** · {when} · {len(rows)} {t('tokens')}")
        st.caption(t("Loading the live scan; this is what the scout found on its last run."))
        st.dataframe(pd.DataFrame({
            t("Token"): [str(r.get("symbol") or "?").upper()[:12] for r in rows],
            t("Score"): [int(r.get("score") or 0) for r in rows],
            t("Risk"): [f"{BAND_ICON.get(r.get('band'), '⚪')} {t(r.get('band') or 'NO DATA')}" for r in rows],
            t("Sell $1k"): [f"⛔ {t('NO ROUTE')}" if r.get("sellable") is False
                            else ("—" if r.get("exit_loss_pct") is None else f"-{r['exit_loss_pct']:.1f}%") for r in rows],
        }), hide_index=True, width="stretch", height=min(38 * (len(rows) + 1) + 4, 420))


def render(t, money_short, open_investigation):
    """Draw the radar. open_investigation(mint) is a button callback that
    switches to the full investigation of that token."""
    st.markdown(f"### 📡 {t('Radar')}")
    top = st.columns([3, 1])
    top[0].caption(t("The scout screens the newest and trending Solana pools on its own, ranked by risk. Live CoinGecko and Solana data, refreshed every 5 minutes."))
    if top[1].button(f"🔄 {t('Refresh scan')}", width="stretch"):
        scan.clear()

    # While the live scan runs (10-20 s on a cold start), show the scout's
    # latest saved run so the page is never empty.
    preview = st.empty()
    _preview_last_run(preview, t)
    with st.spinner(t("The scout is screening new and trending pools...")):
        results = [r for r in scan(RADAR_PER_SOURCE) if r.get("ok")]
    preview.empty()
    if not results:
        st.warning(t("Could not load new pools from CoinGecko."))
        return
    order = {"HIGH_RISK": 0, "REVIEW_REQUIRED": 1, "INSUFFICIENT_DATA": 2, "LOW_RISK_SIGNALS": 3}
    rows = pd.DataFrame([_row(r) for r in results])
    rows = rows.assign(rank=rows["verdict"].map(order)).sort_values(
        ["score", "rank"], ascending=[False, True]).drop(columns="rank")
    by_mint = {r["pool"]["token"]: r for r in results}

    # --- Stat strip
    counts = rows["verdict"].value_counts()
    grounding = rows["grounding"].dropna()
    sellable = int((rows["exit_loss"].fillna(100) < 10).sum())
    tiles = [
        (t("TOKENS SCANNED"), len(rows), "#dbe6ff"),
        (t("SELLABLE UNDER 10% LOSS"), f"{sellable}/{len(rows)}", "#55e6d0"),
        (t("HIGH RISK"), int(counts.get("HIGH_RISK", 0)), VERDICT_STYLE["HIGH_RISK"][1]),
        (t("REVIEW REQUIRED"), int(counts.get("REVIEW_REQUIRED", 0)), VERDICT_STYLE["REVIEW_REQUIRED"][1]),
        (t("LOW RISK SIGNALS"), int(counts.get("LOW_RISK_SIGNALS", 0)), VERDICT_STYLE["LOW_RISK_SIGNALS"][1]),
        (t("MEMO POINTS VERIFIED"), f"{grounding.mean():.0f}%" if len(grounding) else "—", "#55e6d0"),
    ]
    st.markdown(
        '<div class="stat-strip">' + "".join(
            f'<div class="stat"><div class="stat-value" style="color:{color}">{value}</div>'
            f'<div class="stat-label">{escape(label)}</div></div>'
            for label, value, color in tiles
        ) + "</div>",
        unsafe_allow_html=True,
    )
    track_view.render(t)

    # --- Filters
    f1, f2 = st.columns([3, 2])
    verdicts = f1.pills(
        t("Risk"), list(VERDICT_STYLE), selection_mode="multi", default=list(VERDICT_STYLE),
        format_func=lambda v: f"{VERDICT_STYLE[v][0]} {t(VERDICT_STYLE[v][2])}", key="radar_verdicts",
    ) or list(VERDICT_STYLE)
    source = f2.pills(
        t("Source"), ["all", "new", "trending"], default="all",
        format_func=lambda s: {"all": t("All pools"), "new": f"🆕 {t('New pools')}", "trending": f"🔥 {t('Trending pools')}"}[s],
        key="radar_source",
    ) or "all"
    view = rows[rows["verdict"].isin(verdicts)]
    if source != "all":
        view = view[view["source"] == source]
    view = view.reset_index(drop=True)

    left, right = st.columns([1.35, 1])

    # --- Screening queue
    with left.container(border=True):
        st.markdown(f"**{t('Screening queue')}** · {len(view)} {t('tokens, highest risk first')}")
        def exit_text(row):
            if row["no_route"]:
                return f"⛔ {t('NO ROUTE')}"
            if row["exit_loss"] is None or (isinstance(row["exit_loss"], float) and math.isnan(row["exit_loss"])):
                return "—"
            return f"-{row['exit_loss']:.1f}%"

        table = pd.DataFrame({
            t("Token"): view["symbol"],
            t("Score"): view["score"].fillna(0).astype(int),
            t("Risk"): [f"{VERDICT_STYLE[v][0]} {t(SHORT[v])}" for v in view["verdict"]],
            t("Sell $1k"): [exit_text(row) for _, row in view.iterrows()],
            t("Liquidity"): [money_short(v) if v else "—" for v in view["reserve"]],
            t("24h vol"): [money_short(v) if v else "—" for v in view["volume"]],
            t("Age"): [_age(v, t) for v in view["age_days"]],
            "7d": [f"{v:+.0f}%" if v is not None and not math.isnan(v) else "—" for v in view["change_7d"]],
        })
        event = st.dataframe(
            table, hide_index=True, width="stretch", height=min(38 * (len(table) + 1) + 4, 460),
            on_select="rerun", selection_mode="single-row", key="radar_table",
            column_config={t("Score"): st.column_config.ProgressColumn(
                t("Score"), min_value=0, max_value=100, format="%d", width="small",
                help=t("Risk score: sum of the Skeptic's findings, 0 to 100."))},
        )
        st.caption(t("Tap a row to see its memo. Sell $1k: value lost selling $1,000 on Jupiter right now."))
    selected_rows = event.selection.rows if event and event.selection else []
    selected = view.iloc[selected_rows[0]] if selected_rows else (view.iloc[0] if len(view) else None)

    # --- Risk map: liquidity against trading activity
    with right.container(border=True):
        st.markdown(f"**{t('Risk map')}** · {t('liquidity vs trading activity')}")
        plot = view.dropna(subset=["reserve", "turnover"])
        plot = plot[(plot["reserve"] > 0) & (plot["turnover"] > 0)]
        if len(plot):
            plot = plot.assign(
                label=[t(VERDICT_STYLE[v][2]) for v in plot["verdict"]],
                color=[VERDICT_STYLE[v][1] for v in plot["verdict"]],
                chosen=plot["mint"] == (selected["mint"] if selected is not None else ""),
            )
            base = alt.Chart(plot).encode(
                x=alt.X("reserve:Q", scale=alt.Scale(type="log"), title=t("Liquidity (USD, log)"),
                        axis=alt.Axis(tickCount=5, format="~s")),
                y=alt.Y("turnover:Q", scale=alt.Scale(type="log"), title=t("24h volume ÷ liquidity (log)"),
                        axis=alt.Axis(tickCount=5, format="~g")),
            )
            points = base.mark_circle(opacity=0.9).encode(
                color=alt.Color("color:N", scale=None),
                size=alt.condition("datum.chosen", alt.value(420), alt.value(160)),
                tooltip=[alt.Tooltip("symbol:N", title=t("Token")), alt.Tooltip("label:N", title=t("Verdict"))],
            )
            labels = base.mark_text(align="left", dx=9, dy=-7, fontSize=11, color="#dbe6ff").encode(text="symbol:N")
            chart = (points + labels).properties(height=330).configure_axis(
                gridColor="#22324f", gridOpacity=0.5, domainColor="#2b4f7d", labelColor="#9fb0cc", titleColor="#9fb0cc",
            ).configure_view(strokeOpacity=0)
            st.altair_chart(chart, width="stretch")
            st.caption(t("Bottom-left: thin liquidity and little trading, where most rugs sit. Colour is the memo verdict."))
        else:
            st.caption(t("Not enough liquidity data to plot."))

    # --- Selected token
    if selected is None:
        return
    result = by_mint[selected["mint"]]
    token_detail(result, t, open_investigation, key="radar_open",
                 footer=f"{t('pool')} {short_address(result['pool'].get('pool_address'))}")


def token_detail(result, t, open_investigation, key, footer=""):
    """Verdict, risk card and the first memo points of one investigated token."""
    memo = result.get("memo") or {}
    findings = result["reports"].get("research", {}).get("findings", {})
    mint = findings.get("address") or result.get("mint") or ""
    verdict = memo.get("verdict", "INSUFFICIENT_DATA")
    icon, _, label = VERDICT_STYLE.get(verdict, VERDICT_STYLE["INSUFFICIENT_DATA"])
    mt = t if memo.get("language", "en") == "en" else (lambda text: text)
    with st.container(border=True):
        h1, h2 = st.columns([3, 1])
        h1.markdown(f"#### {escape(str(findings.get('name') or '?'))} ({escape(str(findings.get('symbol') or '?').upper())})")
        h1.caption(f"Mint `{mint}`")
        h2.button(f"🔎 {t('Full investigation')}", width="stretch", key=key,
                  on_click=open_investigation, args=(mint,))
        st.markdown(
            f'<div class="verdict verdict-{escape(verdict)}">'
            f'<div class="verdict-label">📝 {t("MEMO AGENT")} · {icon} {escape(t(label))}</div>'
            f'<div class="verdict-headline">{escape(mt(memo.get("headline", "")))}</div></div>',
            unsafe_allow_html=True,
        )
        risk_col, memo_col = st.columns([1, 1.6])
        risk_col.markdown(ui.risk_card(result["reports"].get("risk"), t, ui.finding_ids(memo), max_factors=5),
                          unsafe_allow_html=True)
        for point in memo.get("points", [])[:4]:
            chips = "".join(f'<span class="cite">{escape(c)}</span>' for c in point.get("citations", []))
            memo_col.markdown(f"- {escape(mt(point['text']))} {chips}", unsafe_allow_html=True)
        points = len(memo.get("points", []))
        total = points + len(memo.get("rejected_points", []))
        st.caption(f"{t('grounding check')}: {points} {t('of')} {total} {t('points verified')}"
                   + (f" · {footer}" if footer else ""))
