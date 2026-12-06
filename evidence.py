"""Evidence ledger: every figure NEXUS shows gets an id that points to its source.

Agents record values here instead of passing bare numbers around, so the UI
can cite [E3] next to a figure and the Skeptic agent can check that anything
written about the token (including the AI memo) matches recorded data.
"""
from datetime import datetime, timezone


class EvidenceLedger:
    def __init__(self):
        self.items = []

    def add(self, label, value, source, unit="", note=None):
        """Record one figure and return its id (E1, E2, ...).

        value: the raw number (or bool / text) exactly as derived from the source.
        source: the endpoint or method it came from, e.g.
            "CoinGecko GET /onchain/networks/solana/tokens/{address}/info".
        unit: "usd", "pct", "count" or "" for plain values; used for display
            and for matching numbers written in text.
        """
        evidence_id = f"E{len(self.items) + 1}"
        self.items.append({
            "id": evidence_id,
            "label": label,
            "value": value,
            "unit": unit,
            "source": source,
            "note": note,
            "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        })
        return evidence_id

    def get(self, evidence_id):
        for item in self.items:
            if item["id"] == evidence_id:
                return item
        return None

    def find(self, label):
        for item in self.items:
            if item["label"] == label:
                return item
        return None

    def as_list(self):
        return list(self.items)


def format_value(item):
    value, unit = item.get("value"), item.get("unit")
    if isinstance(value, bool):
        return "yes" if value else "no"
    if not isinstance(value, (int, float)):
        return str(value)
    if unit == "usd":
        amount = float(value)
        if amount == 0:
            return "$0"
        for limit, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
            if abs(amount) >= limit:
                return f"${amount / limit:,.2f}{suffix}"
        return f"${amount:,.6f}" if abs(amount) < 0.01 else f"${amount:,.2f}"
    if unit == "pct":
        return f"{float(value):.2f}%"
    if unit == "count":
        return f"{int(value):,}"
    return f"{value:,}" if isinstance(value, int) else f"{value:,.4g}"
