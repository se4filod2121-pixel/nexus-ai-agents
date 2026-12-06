from datetime import datetime, timezone

class ResearchAgent:
    name = "Research Agent"

    def run(self, data):
        token = data.get("token", {})
        return {
            "agent": self.name,
            "findings": {
                "name": token.get("name"),
                "symbol": token.get("symbol"),
                "price_usd": token.get("price_usd"),
                "market_cap_usd": token.get("market_cap_usd"),
                "fdv_usd": token.get("fdv_usd"),
                "volume_usd": token.get("volume_usd")
            }
        }


class LiquidityAgent:
    name = "Liquidity Agent"

    def run(self, data):
        pools = data.get("pools", [])
        results = []

        for pool in pools:
            results.append({
                "name": pool.get("name"),
                "reserve_usd": pool.get("reserve_in_usd"),
                "volume_24h": pool.get("volume_usd", {}).get("h24")
                if isinstance(pool.get("volume_usd"), dict) else None
            })

        return {
            "agent": self.name,
            "pool_count": len(pools),
            "findings": results
        }


class SecurityAgent:
    name = "Security Agent"

    def run(self, data):
        token = data.get("token", {})
        checks = {
            "token_name_available": bool(token.get("name")),
            "symbol_available": bool(token.get("symbol")),
            "token_address_available": bool(token.get("address")),
            "decimals_available": token.get("decimals") is not None,
            "pool_data_available": bool(data.get("pools"))
        }

        return {
            "agent": self.name,
            "checks": checks,
            "warning": "These are data-availability checks, not a security audit."
        }


class SkepticAgent:
    name = "Skeptic Agent"

    def run(self, reports):
        warnings = []

        research = reports.get("research", {}).get("findings", {})
        liquidity = reports.get("liquidity", {})

        if not research.get("price_usd"):
            warnings.append("Token price data is missing.")

        if liquidity.get("pool_count", 0) == 0:
            warnings.append("No pool data was returned.")

        if not research.get("market_cap_usd"):
            warnings.append("Market capitalization is unavailable.")

        return {
            "agent": self.name,
            "warnings": warnings,
            "status": "REVIEW REQUIRED" if warnings else "NO BASIC DATA GAPS"
        }


class AuditorAgent:
    name = "Auditor Agent"

    def run(self, reports):
        return {
            "agent": self.name,
            "source": "CoinGecko Onchain API",
            "network": "Solana",
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "agent_reports_received": len(reports),
            "evidence_policy": "Missing data is not treated as proof of safety."
        }


class ManagerAgent:
    def __init__(self):
        self.research = ResearchAgent()
        self.liquidity = LiquidityAgent()
        self.security = SecurityAgent()
        self.skeptic = SkepticAgent()
        self.auditor = AuditorAgent()

    def investigate(self, data):
        reports = {}

        reports["research"] = self.research.run(data)
        reports["liquidity"] = self.liquidity.run(data)
        reports["security"] = self.security.run(data)
        reports["skeptic"] = self.skeptic.run(reports)
        reports["auditor"] = self.auditor.run(reports)

        return reports
