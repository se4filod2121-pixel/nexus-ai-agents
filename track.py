"""Track record: did the radar's warnings come true?

Every scout run saves a snapshot of what NEXUS said about each token (verdict,
risk score, price, liquidity, whether $1,000 could be sold). At least 24 hours
later, follow_up() checks the same tokens again on CoinGecko and Jupiter and
records what happened:

    COLLAPSED  price or liquidity down 90% or more, no longer listed, or no
               longer sellable although it was
    FELL       price down 50% or more
    STUCK      had no sell route when flagged and still has none
    HELD       none of these

Each token is checked once, at the first run 24 h or more after it was first
flagged, so every outcome covers about the same horizon. summary() compares
the tokens NEXUS scored HIGH or CRITICAL with the rest.

    python track.py followup         # check snapshots that are 24 h old or more
    python track.py summary          # print the track record
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from nexus_engine import fetch_exit_quotes, fetch_token_state

TRACK_DIR = Path(__file__).parent / "docs" / "track"
SNAPSHOT_DIR = TRACK_DIR / "snapshots"
OUTCOMES = TRACK_DIR / "outcomes.json"

MIN_HOURS = 24
MAX_HOURS = 7 * 24
COLLAPSE = -90.0
FALL = -50.0
FLAGGED_BANDS = ("HIGH", "CRITICAL")


def _number(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def snapshot_row(result, scanned_at):
    """What NEXUS said about one token at scan time."""
    reports = result["reports"]
    findings = reports.get("research", {}).get("findings", {})
    token = result.get("token") or {}
    risk = reports.get("risk") or {}
    quotes = (reports.get("exit") or {}).get("quotes") or []
    quote = next((q for q in quotes if q["size_usd"] == 1_000), quotes[0] if quotes else None)
    return {
        "mint": result["pool"]["token"],
        "symbol": str(findings.get("symbol") or "?")[:16],
        "source": result.get("source", "new"),
        "scanned_at": scanned_at.isoformat(timespec="seconds"),
        "verdict": (result.get("memo") or {}).get("verdict"),
        "score": risk.get("score"),
        "band": risk.get("band"),
        "price_usd": _number(token.get("price_usd")) or findings.get("price_usd"),
        "reserve_usd": _number(token.get("total_reserve_in_usd")),
        "decimals": token.get("decimals") if token.get("decimals") is not None else findings.get("decimals"),
        "sellable": None if quote is None else not quote.get("error"),
        "exit_loss_pct": None if not quote or quote.get("error") else quote.get("loss_pct"),
    }


def save_snapshot(results, scanned_at, source, directory=SNAPSHOT_DIR):
    rows = [snapshot_row(r, scanned_at) for r in results if r.get("ok")]
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{scanned_at:%Y-%m-%d_%H%M}_{source}.json"
    path.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return path


def load_snapshots(directory=SNAPSHOT_DIR):
    """The first snapshot of every token, oldest first."""
    first = {}
    for path in sorted(directory.glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["mint"] not in first or row["scanned_at"] < first[row["mint"]]["scanned_at"]:
                first[row["mint"]] = row
    return sorted(first.values(), key=lambda row: row["scanned_at"])


def load_outcomes(path=OUTCOMES):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _change(then, now):
    if then in (None, 0) or now is None:
        return None
    return (now / then - 1) * 100


def classify(row, state, sellable_now):
    """Outcome and reason for one token, from its snapshot and its state now."""
    if not state.get("ok") and state.get("listed") is False:
        return "COLLAPSED", "no longer listed on CoinGecko", None, None
    price_change = _change(row.get("price_usd"), state.get("price_usd"))
    reserve_change = _change(row.get("reserve_usd"), state.get("reserve_usd"))
    if price_change is not None and price_change <= COLLAPSE:
        return "COLLAPSED", f"price {price_change:+.0f}%", price_change, reserve_change
    if reserve_change is not None and reserve_change <= COLLAPSE:
        return "COLLAPSED", f"liquidity {reserve_change:+.0f}%", price_change, reserve_change
    if row.get("sellable") and sellable_now is False:
        return "COLLAPSED", "could be sold, now has no sell route", price_change, reserve_change
    if price_change is not None and price_change <= FALL:
        return "FELL", f"price {price_change:+.0f}%", price_change, reserve_change
    if row.get("sellable") is False and sellable_now is False:
        return "STUCK", "still no sell route", price_change, reserve_change
    return "HELD", "price down less than 50%" if price_change is not None else "no price change measured", price_change, reserve_change


def follow_up(now=None, snapshots=None, outcomes=None, state_fn=fetch_token_state, exit_fn=fetch_exit_quotes,
              save=True):
    """Check every token first flagged 24 h to 7 days ago that has no outcome yet."""
    now = now or datetime.now(timezone.utc)
    snapshots = load_snapshots() if snapshots is None else snapshots
    outcomes = load_outcomes() if outcomes is None else outcomes
    done = {o["mint"] for o in outcomes}
    added = []
    for row in snapshots:
        if row["mint"] in done:
            continue
        hours = (now - datetime.fromisoformat(row["scanned_at"])).total_seconds() / 3600
        if not MIN_HOURS <= hours <= MAX_HOURS:
            continue
        state = state_fn(row["mint"])
        if not state.get("ok") and state.get("listed") is not False:
            continue  # CoinGecko failed for another reason: try again next run
        sellable_now = None
        if state.get("ok") and state.get("price_usd"):
            quotes = exit_fn(row["mint"], state.get("decimals") or row.get("decimals"), state["price_usd"], (1_000,))
            if quotes.get("ok") and quotes.get("quotes"):
                sellable_now = not quotes["quotes"][0].get("error")
        outcome, reason, price_change, reserve_change = classify(row, state, sellable_now)
        added.append({
            **{key: row.get(key) for key in ("mint", "symbol", "source", "scanned_at", "verdict", "score", "band",
                                              "price_usd", "reserve_usd", "sellable")},
            "checked_at": now.isoformat(timespec="seconds"),
            "hours_later": round(hours, 1),
            "price_now": state.get("price_usd"),
            "reserve_now": state.get("reserve_usd"),
            "sellable_now": sellable_now,
            "price_change_pct": None if price_change is None else round(price_change, 1),
            "reserve_change_pct": None if reserve_change is None else round(reserve_change, 1),
            "outcome": outcome,
            "reason": reason,
        })
    outcomes = outcomes + added
    if save and added:
        OUTCOMES.parent.mkdir(parents=True, exist_ok=True)
        OUTCOMES.write_text(json.dumps(outcomes, indent=1), encoding="utf-8")
    return added, outcomes


def _group(rows):
    changes = [r["price_change_pct"] for r in rows if r.get("price_change_pct") is not None]
    collapsed = sum(r["outcome"] == "COLLAPSED" for r in rows)
    fell = sum(r["outcome"] == "FELL" for r in rows)
    stuck = sum(r["outcome"] == "STUCK" for r in rows)
    bad = collapsed + fell + stuck
    return {
        "tokens": len(rows),
        "collapsed": collapsed,
        "fell": fell,
        "stuck": stuck,
        "held": len(rows) - bad,
        "bad_pct": round(bad / len(rows) * 100, 1) if rows else None,
        "collapsed_pct": round(collapsed / len(rows) * 100, 1) if rows else None,
        "collapsed_or_fell_pct": round((collapsed + fell) / len(rows) * 100, 1) if rows else None,
        "median_price_change_pct": round(median(changes), 1) if changes else None,
    }


def summary(outcomes=None, snapshots=None):
    """Outcomes of the tokens NEXUS flagged (HIGH or CRITICAL) against the rest."""
    outcomes = load_outcomes() if outcomes is None else outcomes
    snapshots = load_snapshots() if snapshots is None else snapshots
    flagged = [o for o in outcomes if o.get("band") in FLAGGED_BANDS]
    others = [o for o in outcomes if o.get("band") not in FLAGGED_BANDS]
    done = {o["mint"] for o in outcomes}
    return {
        "flagged": _group(flagged),
        "others": _group(others),
        "checked": len(outcomes),
        "waiting": sum(1 for row in snapshots if row["mint"] not in done),
        "tracked": len(snapshots),
        "first_scan": snapshots[0]["scanned_at"] if snapshots else None,
    }


def main():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    parser = argparse.ArgumentParser(description="NEXUS track record")
    parser.add_argument("command", choices=["followup", "summary"])
    args = parser.parse_args()
    if args.command == "followup":
        added, _ = follow_up()
        print(f"{len(added)} token(s) followed up: "
              + ", ".join(f"{o['symbol']} {o['outcome']}" for o in added))
    print(json.dumps(summary(), indent=1))


if __name__ == "__main__":
    main()
