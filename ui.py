"""Small HTML pieces shared by the investigation page and the radar."""
from html import escape

BAND_COLOR = {"LOW": "#3ddc97", "ELEVATED": "#f5b544", "HIGH": "#ff8a4c", "CRITICAL": "#ff5d73"}


def finding_ids(memo):
    """Map Skeptic finding text to its F# id, as the memo numbered them."""
    return {f["text"]: f["id"] for f in (memo.get("context") or {}).get("findings", [])}


def risk_card(risk, t, ids, max_factors=6):
    """Score, band and one bar per factor with the finding it rests on."""
    if not risk:
        return ""
    color = BAND_COLOR.get(risk["band"], "#8a97ad")
    rows = []
    for factor in risk["factors"][:max_factors]:
        fid = ids.get(factor["finding"])
        chip = f'<span class="cite">{escape(fid)}</span>' if fid else ""
        width = min(100, factor["points"] * 2)
        rows.append(
            f'<div class="rf"><div class="rf-head"><span>{escape(t(factor["factor"]))} {chip}</span>'
            f'<span>+{factor["points"]}</span></div>'
            f'<div class="rf-bar"><div style="width:{width}%;background:{color}"></div></div></div>'
        )
    if not rows:
        rows.append(f'<div class="rf-none">{escape(t("No warnings or evidence gaps added points."))}</div>')
    hidden = len(risk["factors"]) - max_factors
    more = f'<div class="rf-none">+{hidden} {escape(t("more"))}</div>' if hidden > 0 else ""
    return (
        f'<div class="risk-card" style="border-color:{color}">'
        f'<div class="risk-top"><div class="risk-score" style="color:{color}">{risk["score"]}'
        f'<span>/100</span></div><div class="risk-band" style="background:{color}">{escape(t(risk["band"]))}</div></div>'
        f'<div class="risk-label">{escape(t("RISK SCORE"))} · {escape(t("sum of the findings below"))}</div>'
        + "".join(rows) + more + "</div>"
    )


CSS = """
.risk-card {border:1px solid; border-radius:14px; padding:14px 16px; background:#0d1830; margin:6px 0 12px 0;}
.risk-top {display:flex; align-items:center; justify-content:space-between;}
.risk-score {font-size:40px; font-weight:800; line-height:1;}
.risk-score span {font-size:15px; color:#aebdd9; font-weight:600; margin-left:3px;}
.risk-band {color:#08111f; font-weight:800; font-size:12px; letter-spacing:.8px; padding:4px 10px; border-radius:8px;}
.risk-label {font-size:12.5px; letter-spacing:.5px; color:#b4c4e0; margin:6px 0 10px 0;}
.rf {margin:7px 0;}
.rf-head {display:flex; justify-content:space-between; font-size:13px; color:#dbe6ff;}
.rf-bar {height:6px; border-radius:4px; background:#1a2742; margin-top:4px; overflow:hidden;}
.rf-bar div {height:100%; border-radius:4px;}
.rf-none {font-size:13px; color:#aebdd9; margin-top:6px;}
.exit-row {display:flex; justify-content:space-between; align-items:center; padding:8px 0; border-bottom:1px solid #1a2742; font-size:14px;}
.exit-row:last-child {border-bottom:none;}
.exit-pill {font-weight:700; font-size:12px; padding:2px 8px; border-radius:7px; color:#08111f;}
"""


def exit_table(exit_report, t, money_short):
    """One row per quoted sell size: received amount, loss and route."""
    rows = []
    for quote in exit_report.get("quotes", []):
        size = f"${quote['size_usd']:,}"
        if quote.get("error"):
            pill, color, detail = t("NO ROUTE"), "#ff5d73", escape(t(quote["error"]))
        else:
            loss = quote["loss_pct"]
            color = "#3ddc97" if loss < 3 else "#f5b544" if loss < 10 else "#ff8a4c" if loss < 25 else "#ff5d73"
            pill = f"-{loss:.2f}%" if loss >= 0 else f"+{abs(loss):.2f}%"
            detail = f"{t('returns')} <b>{money_short(quote['received_usd'])}</b> · {escape(quote.get('route') or '')}"
        rows.append(
            f'<div class="exit-row"><span>{t("Sell")} <b>{size}</b></span>'
            f'<span style="flex:1;margin:0 12px;color:#9fb0cc;font-size:13px">{detail}</span>'
            f'<span class="exit-pill" style="background:{color}">{pill}</span></div>'
        )
    return "".join(rows)
