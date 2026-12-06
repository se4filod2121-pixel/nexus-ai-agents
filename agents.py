from datetime import datetime, timezone


def short_address(address):
    address = str(address or "unknown")
    return address if len(address) <= 12 else f"{address[:6]}…{address[-4:]}"


class ResearchAgent:
    name = "Research Agent"

    @staticmethod
    def to_number(value):
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    @classmethod
    def volume_24h(cls, value):
        if isinstance(value, dict):
            return cls.to_number(value.get("h24"))
        return cls.to_number(value)

    def run(self, data):
        token = data.get("token", {})
        fields = {
            "name": token.get("name"),
            "symbol": token.get("symbol"),
            "price_usd": self.to_number(token.get("price_usd")),
            "market_cap_usd": self.to_number(token.get("market_cap_usd")),
            "fdv_usd": self.to_number(token.get("fdv_usd")),
            "volume_usd": self.to_number(token.get("volume_usd")),
            "volume_24h_usd": self.volume_24h(token.get("volume_usd")),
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

    # Heuristic thresholds (not proof of manipulation, only reasons to look closer).
    RESERVE_TO_VOLUME_LIMIT = 100

    def pool_flags(self, pool):
        reasons = []
        reserve = self.to_number(pool.get("reserve_in_usd") or pool.get("reserve_usd"))
        vol = pool.get("volume_usd")
        if not isinstance(vol, dict):
            return reasons
        h6 = self.to_number(vol.get("h6"))
        h24 = self.to_number(vol.get("h24"))
        if h24 > 0 and h6 == 0:
            reasons.append("No trading volume in the last 6 hours.")
        if reserve > 0 and h24 > 0 and reserve / h24 > self.RESERVE_TO_VOLUME_LIMIT:
            reasons.append(
                f"Reported reserve is {reserve / h24:,.0f}x the 24h volume; "
                "the reserve figure may be unreliable."
            )
        if reserve > 0 and h24 == 0:
            reasons.append("Reserve reported but no 24h volume.")
        return reasons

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

        volumes = []
        for pool in verified:
            vol = pool.get("volume_usd")
            raw = vol.get("h24") if isinstance(vol, dict) else pool.get("volume_24h_usd")
            if raw is not None:
                volumes.append(self.to_number(raw))

        flagged = []
        for pool in verified:
            reasons = self.pool_flags(pool)
            if reasons:
                flagged.append({
                    "address": pool.get("address"),
                    "name": pool.get("name"),
                    "reasons": reasons,
                })
        flagged_addresses = {item["address"] for item in flagged}
        clean_reserves = [
            self.to_number(pool.get("reserve_in_usd") or pool.get("reserve_usd"))
            for pool in verified
            if pool.get("address") not in flagged_addresses
            and (pool.get("reserve_in_usd") or pool.get("reserve_usd")) is not None
        ]

        total_reserve = sum(reserves)
        # Flagged pools report reserves that may be inflated, so they would
        # distort the concentration figure; use unflagged pools only.
        clean_total = sum(clean_reserves)
        concentration = (
            max(clean_reserves) / clean_total * 100
            if clean_total > 0 else None
        )

        return {
            "agent": "Liquidity Agent",
            "status": "ANALYZED" if verified else "INCOMPLETE",
            "verified_pool_count": len(verified),
            "pool_count": len(verified),
            "unverified_pool_count": len(pools) - len(verified),
            "total_reported_reserve_usd": total_reserve if reserves else None,
            "reserve_excluding_flagged_usd": sum(clean_reserves) if clean_reserves else None,
            "flagged_pools": flagged,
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

# Stablecoins whose issuer keeps mint and freeze authority on purpose (to
# issue/redeem and to comply with legal orders). Matched by exact mint
# address only, so a copycat token with the same name or symbol is not
# treated as the real one.
ISSUER_STABLECOINS = {
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": ("USDC", "Circle"),
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": ("USDT", "Tether"),
    "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo": ("PYUSD", "Paxos"),
}


class SecurityAgent:
    name = "Security Agent"

    def run(self, data):
        token = data.get("token", {})
        pools = data.get("pools", [])
        mint = data.get("mint_info", {})
        address = data.get("mint") or token.get("address")
        issuer = ISSUER_STABLECOINS.get(address)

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
                assessment = (
                    "ISSUER-CONTROLLED STABLECOIN" if issuer
                    else "REVIEW REQUIRED"
                )
            else:
                assessment = "NO ACTIVE MINT/FREEZE AUTHORITY"

        context = None
        if issuer:
            symbol, company = issuer
            context = (
                f"{symbol}, {company} tarafından çıkarılan bilinen bir stablecoin "
                "(mint adresiyle eşleşti). Mint ve freeze authority'nin aktif olması "
                "bu tür tokenlarda beklenen bir durumdur: ihraççı token basar/yakar "
                "ve yasal talepler için hesap dondurabilir."
            )

        return {
            "agent": self.name,
            "issuer_stablecoin": issuer,
            "context": context,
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
        notes = []

        research = reports.get("research", {}).get("findings", {})
        liquidity = reports.get("liquidity", {})
        security = reports.get("security", {})
        mint = security.get("mint_info", {})

        if research.get("price_usd") is None:
            evidence_gaps.append("Token fiyatı mevcut değil.")

        if research.get("market_cap_usd") is None:
            evidence_gaps.append("Piyasa değeri mevcut değil.")

        pools = liquidity.get("pools", [])
        unverified = liquidity.get("unverified_pool_count", 0)
        matched_pools = [
            pool for pool in pools
            if pool.get("token_match") is True
        ]
        for item in liquidity.get("flagged_pools", []):
            warnings.append(
                f"Pool {str(item.get('name'))[:30]} ({short_address(item.get('address'))}) flagged: "
                + " ".join(item.get("reasons", []))
            )
        reserves = []
        for pool in matched_pools:
            raw = pool.get("reserve_in_usd") or pool.get("reserve_usd")
            try:
                # CoinGecko returns numeric fields as strings
                reserves.append(float(raw))
            except (TypeError, ValueError):
                pass

        if not pools and unverified:
            evidence_gaps.append(
                f"İncelenen tokenı içerdiği doğrulanmış havuz bulunamadı "
                f"({unverified} havuz doğrulanamadı)."
            )
        elif not pools:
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
            issuer = security.get("issuer_stablecoin")
            active = [
                label for label, key in (
                    ("Mint authority", "mint_authority"),
                    ("Freeze authority", "freeze_authority"),
                )
                if mint.get(key)
            ]
            if issuer and active:
                notes.append(
                    f"{' ve '.join(active)} aktif; {issuer[0]} için beklenen durum "
                    f"({issuer[1]} kontrolünde)."
                )
            else:
                for label in active:
                    warnings.append(f"{label} aktif.")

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
            "notes": notes,
            "principle": "Sorun tespit edilmemesi güvenliğin kanıtı değildir."
        }


class AuditorAgent:
    name = "Auditor Agent"

    def run(self, reports):
        return {
            "agent": self.name,
            "source": "CoinGecko Onchain API",
            "network": "Solana",
            "checked_at": datetime.now().astimezone().strftime("%d.%m.%Y %H:%M:%S %Z"),
            "agents_reviewed_count": len(reports),
            "agents_reviewed": [
                report.get("agent", key) for key, report in reports.items()
            ],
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
