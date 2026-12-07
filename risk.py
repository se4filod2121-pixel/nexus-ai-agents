"""Risk score: 0 (no risk signals found) to 100 (many serious ones).

The score is a sum of points for the Skeptic's warnings and evidence gaps,
so it is fully explained by findings the user can read. Each factor keeps
the finding text it came from; the app links it to its F# id. It is a way
to rank tokens, not a probability or a promise that a token is safe.
"""

# (keyword in the finding, factor name, points)
WARNING_POINTS = [
    ("No sell route", "Cannot be sold", 45),
    ("honeypot", "Honeypot flag", 45),
    ("Exit trap risk", "Exit trap", 35),
    ("Mint authority is active", "Mint authority active", 25),
    ("Mint authority: CoinGecko reports", "Data sources disagree", 15),
    ("Freeze authority: CoinGecko reports", "Data sources disagree", 15),
    ("Freeze authority is active", "Freeze authority active", 20),
    ("Permanent delegate", "Permanent delegate", 25),
    ("Transfer hook", "Transfer hook", 15),
    ("Transfer fee", "Transfer fee", 10),
    ("Default account state", "Accounts start frozen", 15),
    ("Non-transferable", "Non-transferable", 25),
    ("Pausable", "Transfers can be paused", 15),
    ("Thin liquidity", "Thin liquidity", 20),
    ("Costly exit", "Costly exit", 15),
    ("One holder owns", "Single-holder concentration", 15),
    ("Top 10 holders own", "Top-10 concentration", 10),
    ("Developer wallet holds", "Developer holding", 10),
    ("below its 30-day high", "Deep drawdown", 15),
    ("Price rose", "Sharp pump", 10),
    ("Newly listed", "Newly listed", 10),
    ("Decimals differ", "Data sources disagree", 15),
    ("Total supply differs", "Data sources disagree", 10),
    ("flagged:", "Unreliable pool", 5),
]
OTHER_WARNING_POINTS = 10
GAP_POINTS = 3
GAP_CAP = 15

BANDS = [(75, "CRITICAL"), (50, "HIGH"), (20, "ELEVATED"), (0, "LOW")]


def score(skeptic):
    """Return {"score", "band", "factors": [{"factor", "points", "finding"}]}."""
    factors = []
    for text in skeptic.get("warnings", []):
        match = next(((name, points) for key, name, points in WARNING_POINTS if key in text), None)
        name, points = match or ("Other warning", OTHER_WARNING_POINTS)
        factors.append({"factor": name, "points": points, "finding": text})

    gap_total = 0
    for text in skeptic.get("evidence_gaps", []):
        points = min(GAP_POINTS, GAP_CAP - gap_total)
        if points <= 0:
            break
        gap_total += points
        factors.append({"factor": "Missing evidence", "points": points, "finding": text})

    total = min(100, sum(f["points"] for f in factors))
    band = next(name for floor, name in BANDS if total >= floor)
    factors.sort(key=lambda f: -f["points"])
    return {"score": total, "band": band, "factors": factors}
