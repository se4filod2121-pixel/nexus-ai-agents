from datetime import datetime, timezone


class ResearchAgent:
    name = "Research Agent"

    @staticmethod
    def to_number(value):
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    def run(self, data):
        token = data.get("token", {})
        fields = {
            "name": token.get("name"),
            "symbol": token.get("symbol"),
            "price_usd": self.to_number(token.get("price_usd")),
            "market_cap_usd": self.to_number(token.get("market_cap_usd")),
            "fdv_usd": self.to_number(token.get("fdv_usd")),
            "volume_usd": self.to_number(token.get("volume_usd")),
            "address": token.get("address"),
            "decimals": token.get("decimals"),
        }
        return {"agent": self.name, "findings": fields}



class LiquidityAgent:
    @staticmethod
    def to_number(value):
        try:
            return float(value) if value is not None else 0.0
        except (TypeError, ValueError):
            return 0.0

    def analyze(self, data):
        pools = data.get("pools", [])
        verified = [
            pool for pool in pools
            if pool.get("token_match") is True
        ]

        reserves = [
            self.to_number((pool.get("reserve_in_usd") or pool.get("reserve_usd")))
            for pool in verified
            if (pool.get("reserve_in_usd") or pool.get("reserve_usd")) is not None
        ]

        volumes = [
            self.to_number(
                (pool.get("volume_usd") or {}).get("h24") or pool.get("volume_24h_usd")
            )
            for pool in verified
            if isinstance(pool.get("volume_usd"), dict)
            and (pool.get("volume_usd") or {}).get("h24") or pool.get("volume_24h_usd") is not None
        ]

        total_reserve = sum(reserves)
        largest_reserve = max(reserves) if reserves else 0.0
        concentration = (
            largest_reserve / total_reserve * 100
            if total_reserve > 0 else None
        )

        return {
            "agent": "Liquidity Agent",
            "status": "ANALYZED" if verified else "INCOMPLETE",
            "verified_pool_count": len(verified),
            "pool_count": len(verified),
            "unverified_pool_count": len(pools) - len(verified),
            "total_reported_reserve_usd": total_reserve if reserves else None,
            "total_volume_24h_usd": sum(volumes) if volumes else None,
            "largest_pool_share_percent": concentration,
            "pools": verified,
            "warning": (
                "Rezerv değerleri havuz sağlayıcısının bildirdiği değerlerdir; "
                "tek başına gerçek işlem derinliğini veya gerçekleşebilir fiyatı garanti etmez."
            )
        }

    def run(self, data):
        return self.analyze(data)

class SecurityAgent:
    name = "Security Agent"

    def run(self, data):
        token = data.get("token", {})
        pools = data.get("pools", [])
        mint = data.get("mint_info", {})

        checks = {
            "name_available": bool(token.get("name")),
            "symbol_available": bool(token.get("symbol")),
            "address_available": bool(token.get("address")),
            "decimals_available": token.get("decimals") is not None,
            "pool_data_available": bool(pools),
        }

        risk_flags = []

        if not mint.get("ok"):
            risk_flags.append("Solana mint yetki bilgileri alınamadı.")
            assessment = "INCOMPLETE"
        else:
            if mint.get("mint_authority"):
                risk_flags.append("Mint authority aktif: Yeni token basılabilir.")

            if mint.get("freeze_authority"):
                risk_flags.append("Freeze authority aktif: Token hesapları dondurulabilir.")

            if not mint.get("initialized"):
                risk_flags.append("Mint hesabı başlatılmış görünmüyor.")

            if mint.get("mint_authority") or mint.get("freeze_authority"):
                assessment = "REVIEW REQUIRED"
            else:
                assessment = "NO ACTIVE MINT/FREEZE AUTHORITY"

        return {
            "agent": self.name,
            "checks": checks,
            "mint_info": mint,
            "risk_flags": risk_flags,
            "assessment": assessment,
            "warning": "Bu kontroller tam bir akıllı sözleşme güvenlik denetimi değildir."
        }


class SkepticAgent:
    name = "Skeptic Agent"

    def run(self, reports):
        warnings = []
        evidence_gaps = []
        cross_checks = []

        research = reports.get("research", {}).get("findings", {})
        liquidity = reports.get("liquidity", {})
        security = reports.get("security", {})
        mint = security.get("mint_info", {})

        if research.get("price_usd") is None:
            evidence_gaps.append("Token fiyatı mevcut değil.")

        if research.get("market_cap_usd") is None:
            evidence_gaps.append("Piyasa değeri mevcut değil.")

        pools = liquidity.get("findings", [])
        matched_pools = [
            pool for pool in pools
            if pool.get("token_match") is True
        ]
        reserves = [
            (pool.get("reserve_in_usd") or pool.get("reserve_usd"))
            for pool in matched_pools
            if isinstance((pool.get("reserve_in_usd") or pool.get("reserve_usd")), (int, float))
        ]

        if not pools:
            evidence_gaps.append("Likidite havuzu verisi bulunamadı.")
        elif not matched_pools:
            evidence_gaps.append(
                "İncelenen tokenı içerdiği doğrulanmış havuz bulunamadı."
            )
        elif not reserves:
            evidence_gaps.append(
                "Eşleşen havuzların rezerv değerleri doğrulanamadı."
            )
        else:
            cross_checks.append(
                f"{len(reserves)} eşleşen havuzun rezerv verisi incelendi."
            )

        if not mint.get("ok"):
            evidence_gaps.append("Solana mint yetki verisi doğrulanamadı.")
        else:
            if mint.get("mint_authority"):
                warnings.append("Mint authority aktif.")
            if mint.get("freeze_authority"):
                warnings.append("Freeze authority aktif.")

            token_decimals = research.get("decimals")
            chain_decimals = mint.get("decimals")

            if token_decimals is not None and chain_decimals is not None:
                if int(token_decimals) != int(chain_decimals):
                    warnings.append("Decimals bilgileri uyuşmuyor.")
                else:
                    cross_checks.append(
                        "CoinGecko ve Solana decimals bilgileri eşleşiyor."
                    )

        status = (
            "REVIEW REQUIRED" if warnings
            else "INCOMPLETE EVIDENCE" if evidence_gaps
            else "NO ISSUES FOUND IN CHECKED INDICATORS"
        )

        return {
            "agent": self.name,
            "status": status,
            "warnings": warnings,
            "evidence_gaps": evidence_gaps,
            "cross_checks": cross_checks,
            "principle": "Sorun tespit edilmemesi güvenliğin kanıtı değildir."
        }


class AuditorAgent:
    name = "Auditor Agent"

    def run(self, reports):
        return {
            "agent": self.name,
            "source": "CoinGecko Onchain API",
            "network": "Solana",
            "checked_at": datetime.now().astimezone().strftime("%d.%m.%Y %H:%M:%S"),
            "agents_reviewed_count": len(reports),
            "evidence_policy": "Claims must be supported by returned data.",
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

        # Skeptic independently challenges the first three reports.
        reports["skeptic"] = self.skeptic.run(reports)

        # Auditor records which reports were reviewed.
        reports["auditor"] = self.auditor.run(reports)

        return reports
