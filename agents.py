from datetime import datetime, timezone

import risk
import tracing
from evidence import EvidenceLedger, format_value

CG_TOKEN = "CoinGecko GET /onchain/networks/solana/tokens/{address}"
CG_POOLS = "CoinGecko GET /onchain/networks/solana/tokens/{address}/pools"
CG_OHLCV = "CoinGecko GET /onchain/networks/solana/pools/{pool}/ohlcv/day"
JUP_QUOTE = "Jupiter GET /swap/v1/quote (sell token for a stablecoin)"
CG_INFO = "CoinGecko GET /onchain/networks/solana/tokens/{address}/info"
CG_HOLDERS = "CoinGecko GET /onchain/networks/solana/tokens/{address}/top_holders"
RPC_MINT = "Solana RPC getAccountInfo (mint account)"
RPC_LARGEST = "Solana RPC getTokenLargestAccounts + getTokenSupply"


def to_float(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def record(data, label, value, source, unit="", note=None):
    """Add a figure to the run's evidence ledger; returns its id, or None."""
    ledger = data.get("ledger") if isinstance(data, dict) else None
    if ledger is None or value is None:
        return None
    return ledger.add(label, value, source, unit, note)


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
        evidence = {
            "price_usd": record(data, "Price (USD)", fields["price_usd"], CG_TOKEN, "usd"),
            "market_cap_usd": record(data, "Market cap (USD)", fields["market_cap_usd"], CG_TOKEN, "usd"),
            "fdv_usd": record(data, "Fully diluted valuation (USD)", fields["fdv_usd"], CG_TOKEN, "usd"),
            "volume_24h_usd": record(data, "24h token volume (USD)", fields["volume_24h_usd"], CG_TOKEN, "usd"),
        }
        history = self.price_history(data, evidence)
        return {"agent": self.name, "findings": fields, "evidence": evidence, "history": history}

    @staticmethod
    def price_history(data, evidence):
        """7-day and 30-day change and the drop from the 30-day high, from daily closes."""
        raw = data.get("price_history") or {}
        closes = [close for _, close in raw.get("closes", [])]
        if not raw.get("ok") or len(closes) < 2:
            return {"ok": False, "error": raw.get("error", "No price history.")}
        last = closes[-1]

        def change(days):
            if len(closes) <= days or not closes[-1 - days]:
                return None
            return (last / closes[-1 - days] - 1) * 100

        high = max(closes)
        history = {
            "ok": True,
            "days": len(closes),
            "closes": raw["closes"],
            "change_7d_pct": change(7),
            "change_30d_pct": change(30),
            "drawdown_pct": (last / high - 1) * 100 if high else None,
        }
        evidence["history_days"] = record(data, "Days of daily price history", len(closes), CG_OHLCV, "count")
        if history["change_7d_pct"] is not None:
            evidence["change_7d_pct"] = record(data, "7-day price change", history["change_7d_pct"], CG_OHLCV, "pct")
        if history["change_30d_pct"] is not None:
            evidence["change_30d_pct"] = record(data, "30-day price change", history["change_30d_pct"], CG_OHLCV, "pct")
        evidence["drawdown_pct"] = record(data, "Drop from the 30-day high", history["drawdown_pct"], CG_OHLCV, "pct")
        return history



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

        ages = []
        now = datetime.now(timezone.utc)
        for pool in verified:
            created = pool.get("pool_created_at")
            try:
                ages.append((now - datetime.fromisoformat(str(created).replace("Z", "+00:00"))).total_seconds() / 86400)
            except (TypeError, ValueError):
                pass
        oldest_pool_days = max(ages) if ages else None

        evidence = {
            "oldest_pool_age_days": record(data, "Age of the oldest verified pool (days)", round(oldest_pool_days, 2) if oldest_pool_days is not None else None, CG_POOLS),
            "verified_pool_count": record(data, "Verified pools (top 10 by 24h volume)", len(verified), CG_POOLS, "count"),
            "total_reported_reserve_usd": record(data, "Reported reserves, verified pools (USD)", total_reserve if reserves else None, CG_POOLS, "usd"),
            "reserve_excluding_flagged_usd": record(data, "Reserves of unflagged pools (USD)", sum(clean_reserves) if clean_reserves else None, CG_POOLS, "usd"),
            "total_volume_24h_usd": record(data, "24h volume, verified pools (USD)", sum(volumes) if volumes else None, CG_POOLS, "usd"),
            "largest_pool_share_percent": record(data, "Largest unflagged pool share of reserves", concentration, CG_POOLS, "pct"),
            "flagged_pool_count": record(data, "Pools flagged as unreliable", len(flagged), CG_POOLS, "count"),
        }

        return {
            "agent": "Liquidity Agent",
            "evidence": evidence,
            "status": "ANALYZED" if verified else "INCOMPLETE",
            "verified_pool_count": len(verified),
            "pool_count": len(verified),
            "unverified_pool_count": len(pools) - len(verified),
            "total_reported_reserve_usd": total_reserve if reserves else None,
            "reserve_excluding_flagged_usd": sum(clean_reserves) if clean_reserves else None,
            "flagged_pools": flagged,
            "total_volume_24h_usd": sum(volumes) if volumes else None,
            "largest_pool_share_percent": concentration,
            "oldest_pool_age_days": oldest_pool_days,
            "pools": verified,
            "warning": (
                "Reserves are as reported by each pool; on their own they do not "
                "guarantee real trading depth or an executable price."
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
    "USD1ttGY1N17NEEHLmELoaybftRBUSErhqYiQzvEmuB": ("USD1", "World Liberty Financial"),
}


# Token-2022 extensions that let someone other than the holder move, tax,
# block or claw back tokens. Not proof of abuse, but a buyer should know.
RISKY_EXTENSIONS = {
    "permanentDelegate": "Permanent delegate: an authority can transfer or burn tokens from any account.",
    "transferFeeConfig": "Transfer fee: a fee is taken on every transfer.",
    "transferHook": "Transfer hook: a program runs on every transfer and can block it.",
    "defaultAccountState": "Default account state: new token accounts can start frozen.",
    "nonTransferable": "Non-transferable: tokens cannot be moved after minting.",
    "pausable": "Pausable: transfers can be paused by an authority.",
}


class SecurityAgent:
    name = "Security Agent"

    def run(self, data):
        token = data.get("token", {})
        pools = data.get("pools", [])
        mint = data.get("mint_info", {})
        info = data.get("token_info") or {}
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
        evidence = {}

        if not mint.get("ok"):
            risk_flags.append("Solana mint authority data could not be read.")
            assessment = "INCOMPLETE"
        else:
            evidence["mint_authority"] = record(data, "Mint authority active (on-chain)", bool(mint.get("mint_authority")), RPC_MINT)
            evidence["freeze_authority"] = record(data, "Freeze authority active (on-chain)", bool(mint.get("freeze_authority")), RPC_MINT)
            evidence["token_program"] = record(data, "Token program (on-chain)", mint.get("token_program"), RPC_MINT)

            if mint.get("mint_authority"):
                risk_flags.append("Mint authority is active: new tokens can be minted.")
            if mint.get("freeze_authority"):
                risk_flags.append("Freeze authority is active: token accounts can be frozen.")
            if mint.get("initialized") is False:
                risk_flags.append("Mint account does not look initialized.")

            risky = [name for name in mint.get("extensions", []) if name in RISKY_EXTENSIONS]
            if mint.get("token_program") == "Token-2022":
                evidence["extensions"] = record(
                    data, "Token-2022 extensions (on-chain)",
                    ", ".join(mint.get("extensions", [])) or "none", RPC_MINT)
            for name in risky:
                risk_flags.append(RISKY_EXTENSIONS[name])

            if mint.get("mint_authority") or mint.get("freeze_authority") or risky:
                assessment = "ISSUER-CONTROLLED STABLECOIN" if issuer else "REVIEW REQUIRED"
            else:
                assessment = "NO ACTIVE MINT/FREEZE AUTHORITY"

        if str(info.get("is_honeypot")).lower() == "yes":
            risk_flags.append("CoinGecko flags this token as a honeypot (buys may not be sellable).")
            assessment = "REVIEW REQUIRED" if not issuer else assessment
        if info:
            evidence["honeypot"] = record(data, "Honeypot flag (CoinGecko)", info.get("is_honeypot") or "unknown", CG_INFO)
            evidence["gt_score"] = record(data, "GeckoTerminal trust score (0-100)", to_float(info.get("gt_score")), CG_INFO)

        context = None
        if issuer:
            symbol, company = issuer
            context = (
                f"{symbol} is a known stablecoin issued by {company} (matched by exact "
                "mint address). Active mint and freeze authority is expected here: the "
                "issuer mints and burns supply and can freeze accounts for legal orders."
            )

        return {
            "agent": self.name,
            "issuer_stablecoin": issuer,
            "context": context,
            "checks": checks,
            "mint_info": mint,
            "risk_flags": risk_flags,
            "assessment": assessment,
            "evidence": evidence,
            "warning": "These checks are not a full smart-contract security audit.",
        }


class HolderAgent:
    """Who holds the supply: concentration, holder count and developer share."""
    name = "Holder Agent"
    TOP10_LIMIT = 50.0        # % of supply held by the top 10 holders
    SINGLE_HOLDER_LIMIT = 20.0

    def run(self, data):
        info = data.get("token_info") or {}
        holders = data.get("top_holders") or []
        chain = data.get("largest_accounts") or {}
        holder_info = info.get("holders") or {}
        distribution = holder_info.get("distribution_percentage") or {}

        top10 = to_float(distribution.get("top_10"))
        if top10 is None and holders:
            top10 = sum(to_float(h.get("percentage")) or 0 for h in holders[:10])
        # In a wallet check, the wallet being checked is often a top holder
        # itself (an exchange, a fund). Its own share is not a risk to it, so
        # it is left out of the concentration checks.
        viewer = data.get("viewer")
        own_pct = next((to_float(h.get("percentage")) or 0 for h in holders[:10]
                        if viewer and h.get("address") == viewer), None)
        others = [h for h in holders if not (viewer and h.get("address") == viewer)]
        if own_pct is not None and top10 is not None:
            top10 = max(0.0, top10 - own_pct)
        largest = max((to_float(h.get("percentage")) or 0 for h in others), default=None)
        count = holder_info.get("count")
        dev_share = to_float(info.get("developer_holding_percentage"))

        evidence = {
            "holder_count": record(data, "Holder count", count, CG_INFO, "count"),
            "top10_pct": record(data, "Top 10 holders' share of supply", top10, CG_INFO, "pct"),
            "largest_holder_pct": record(data, "Largest single holder's share", largest, CG_HOLDERS, "pct"),
            "developer_pct": record(data, "Developer wallet's share", dev_share, CG_INFO, "pct"),
            "rpc_top10_pct": record(
                data, "Top 10 token accounts' share (on-chain)",
                chain.get("top10_share_pct") if chain.get("ok") else None, RPC_LARGEST, "pct",
                note="Token accounts, not owners; pool vaults are included."),
        }

        flags = []
        if top10 is not None and top10 > self.TOP10_LIMIT:
            flags.append(f"Top 10 holders own {top10:.1f}% of supply (above {self.TOP10_LIMIT:.0f}%).")
        if largest is not None and largest > self.SINGLE_HOLDER_LIMIT:
            flags.append(f"One holder owns {largest:.1f}% of supply (above {self.SINGLE_HOLDER_LIMIT:.0f}%).")
        if dev_share is not None and dev_share > 5:
            flags.append(f"Developer wallet holds {dev_share:.1f}% of supply.")

        return {
            "agent": self.name,
            "status": "ANALYZED" if (top10 is not None or holders) else "INCOMPLETE",
            "holder_count": count,
            "top10_pct": top10,
            "largest_holder_pct": largest,
            "developer_pct": dev_share,
            "top_holders": holders[:10],
            "rpc_top10_pct": chain.get("top10_share_pct") if chain.get("ok") else None,
            "rpc_error": None if chain.get("ok") else chain.get("error"),
            "flags": flags,
            "evidence": evidence,
            "own_pct": own_pct,
            "note": "Large holders include exchanges, pools and treasuries; concentration is a reason to look closer, not proof of risk."
            + (f" This wallet itself holds {own_pct:.1f}% of supply; it is left out of the concentration checks."
               if own_pct is not None else ""),
        }


class ExitAgent:
    """Can you get out? Sells of $100, $1,000 and $10,000 quoted on Jupiter."""
    name = "Exit Agent"

    def run(self, data):
        raw = data.get("exit_quotes")
        if not raw:
            return {"agent": self.name, "status": "NOT TESTED", "quotes": [], "evidence": {}}
        if not raw.get("ok"):
            return {"agent": self.name, "status": "NOT TESTED", "quotes": [], "evidence": {},
                    "error": raw.get("error")}
        evidence = {}
        for quote in raw["quotes"]:
            size = f"${quote['size_usd']:,}"
            if quote.get("error"):
                evidence[f"route_{quote['size_usd']}"] = record(
                    data, f"Sell {size}: Jupiter route found", False, JUP_QUOTE, note=quote["error"])
                continue
            evidence[f"received_{quote['size_usd']}"] = record(
                data, f"Sell {size}: USD received", quote["received_usd"], JUP_QUOTE, "usd", note=quote.get("route"))
            evidence[f"loss_{quote['size_usd']}"] = record(
                data, f"Sell {size}: value lost", quote["loss_pct"], JUP_QUOTE, "pct")
        routed = [q for q in raw["quotes"] if not q.get("error")]
        reference = next((q for q in raw["quotes"] if q["size_usd"] == 1_000), raw["quotes"][0])
        if not routed:
            status = "NO SELL ROUTE"
        elif reference.get("error") or (reference.get("loss_pct") or 0) >= SkepticAgent.EXIT_LOSS_WARNING:
            status = "HIGH EXIT COST"
        else:
            status = "SELLABLE"
        return {"agent": self.name, "status": status, "quotes": raw["quotes"], "evidence": evidence}


class SkepticAgent:
    """Challenges the other reports: missing evidence, contradictions between sources."""
    name = "Skeptic Agent"
    THIN_LIQUIDITY_USD = 50_000
    NEW_POOL_DAYS = 1
    MINOR_POOL_SHARE = 5.0     # % of verified reserves below which a flagged pool is only a note
    DRAWDOWN_WARNING = -70.0   # % drop from the 30-day high that raises a warning
    PUMP_WARNING = 300.0       # % rise in 7 days that raises a warning
    PRICE_CLOSE_TOLERANCE = 15.0  # % gap allowed between the live price and today's daily close
    EXIT_LOSS_WARNING = 10.0   # % of a $1,000 sell lost to price impact and fees that raises a warning
    EXIT_TRAP = 25.0           # % lost that counts as a serious exit risk

    def run(self, reports, data=None):
        data = data or {}
        warnings = []
        evidence_gaps = []
        cross_checks = []
        notes = []

        research = reports.get("research", {}).get("findings", {})
        liquidity = reports.get("liquidity", {})
        security = reports.get("security", {})
        holders = reports.get("holders", {})
        mint = security.get("mint_info", {})
        info = data.get("token_info") or {}
        token = data.get("token") or {}

        if research.get("price_usd") is None:
            evidence_gaps.append("Token price is not available.")
        if research.get("market_cap_usd") is None:
            evidence_gaps.append("Market cap is not available.")

        pools = liquidity.get("pools", [])
        unverified = liquidity.get("unverified_pool_count", 0)
        matched_pools = [pool for pool in pools if pool.get("token_match") is True]
        # A flagged pool only matters if it holds a meaningful part of the
        # liquidity; a quiet side pool of a large token is a note, not a warning.
        pool_reserve = {
            pool.get("address"): to_float(pool.get("reserve_in_usd") or pool.get("reserve_usd")) or 0
            for pool in matched_pools
        }
        total_reserve = sum(pool_reserve.values())
        for item in liquidity.get("flagged_pools", []):
            text = (
                f"Pool {str(item.get('name'))[:30]} ({short_address(item.get('address'))}) flagged: "
                + " ".join(item.get("reasons", []))
            )
            share = pool_reserve.get(item.get("address"), 0) / total_reserve * 100 if total_reserve else None
            if share is not None and share < self.MINOR_POOL_SHARE:
                notes.append(f"{text} It holds {share:.1f}% of verified reserves, so it is not counted as a warning.")
            else:
                warnings.append(text)
        reserves = [
            value for value in (
                to_float(pool.get("reserve_in_usd") or pool.get("reserve_usd"))
                for pool in matched_pools
            ) if value is not None
        ]

        if not pools and unverified:
            evidence_gaps.append(
                f"No pool was verified to contain this token ({unverified} pools could not be verified)."
            )
        elif not pools:
            evidence_gaps.append("No liquidity pool data found.")
        elif not matched_pools:
            evidence_gaps.append("No pool was verified to contain this token.")
        elif not reserves:
            evidence_gaps.append("Reserves of the matched pools could not be verified.")
        else:
            cross_checks.append(
                f"Reserve data reviewed for {len(reserves)} matched pool{'' if len(reserves) == 1 else 's'}."
            )

        clean_reserve = liquidity.get("reserve_excluding_flagged_usd")
        if matched_pools and clean_reserve is not None and clean_reserve < self.THIN_LIQUIDITY_USD:
            warnings.append(
                f"Thin liquidity: unflagged pools hold ${clean_reserve:,.0f} in reserves "
                f"(below ${self.THIN_LIQUIDITY_USD:,.0f}); a modest sell can move the price sharply."
            )
        oldest = liquidity.get("oldest_pool_age_days")
        if oldest is not None and oldest < self.NEW_POOL_DAYS:
            minutes = round(oldest * 1440)
            age = (
                f"{oldest * 24:.1f} hours" if oldest * 24 >= 1
                else "under a minute" if minutes < 1
                else f"{minutes} minute{'' if minutes == 1 else 's'}"
            )
            warnings.append(f"Newly listed: the oldest verified pool is {age} old.")

        if holders and holders.get("status") == "INCOMPLETE":
            evidence_gaps.append("Holder distribution is not available from CoinGecko yet.")
        for flag in holders.get("flags", []):
            warnings.append(flag)

        if not mint.get("ok"):
            evidence_gaps.append("Solana mint authority data could not be verified.")
        else:
            issuer = security.get("issuer_stablecoin")
            active = [
                label for label, key in (
                    ("Mint authority", "mint_authority"),
                    ("Freeze authority", "freeze_authority"),
                )
                if mint.get(key)
            ]
            if issuer:
                if active:
                    notes.append(
                        f"{' and '.join(active)} active; expected for {issuer[0]} "
                        f"(controlled by {issuer[1]})."
                    )
                for flag in security.get("risk_flags", []):
                    if not flag.startswith(("Mint authority", "Freeze authority")):
                        notes.append(f"{flag} Issuer-controlled by {issuer[1]}.")
            else:
                for label in active:
                    warnings.append(f"{label} is active.")
                for flag in security.get("risk_flags", []):
                    if not flag.startswith(("Mint authority", "Freeze authority")) and flag not in warnings:
                        warnings.append(flag)

            # Cross-check 1: decimals, CoinGecko vs chain.
            token_decimals = research.get("decimals")
            chain_decimals = mint.get("decimals")
            if token_decimals is not None and chain_decimals is not None:
                if int(token_decimals) != int(chain_decimals):
                    warnings.append("Decimals differ between CoinGecko and the Solana mint account.")
                else:
                    cross_checks.append("Decimals match between CoinGecko and the Solana mint account.")

            # Cross-check 2: authorities, CoinGecko's flags vs chain.
            for label, key in (("Mint authority", "mint_authority"), ("Freeze authority", "freeze_authority")):
                reported = str(info.get(key)).lower() if info.get(key) is not None else None
                if reported not in ("yes", "no"):
                    continue
                on_chain = bool(mint.get(key))
                if (reported == "yes") == on_chain:
                    cross_checks.append(f"{label}: CoinGecko and the chain agree ({'active' if on_chain else 'revoked'}).")
                else:
                    warnings.append(
                        f"{label}: CoinGecko reports '{reported}' but the chain shows "
                        f"{'active' if on_chain else 'revoked'}. The chain is authoritative."
                    )

            # Cross-check 3: total supply, CoinGecko vs chain.
            cg_supply = to_float(token.get("normalized_total_supply"))
            if cg_supply and mint.get("supply_raw") is not None and chain_decimals is not None:
                chain_supply = mint["supply_raw"] / (10 ** int(chain_decimals))
                gap = abs(cg_supply - chain_supply) / max(chain_supply, 1e-12) * 100
                if gap <= 1:
                    cross_checks.append(f"Total supply matches the chain within {gap:.2f}%.")
                else:
                    warnings.append(f"Total supply differs from the chain by {gap:.1f}%.")

        # Cross-check 4: holder concentration, CoinGecko vs RPC token accounts.
        cg_top10, rpc_top10 = holders.get("top10_pct"), holders.get("rpc_top10_pct")
        if cg_top10 is not None and rpc_top10 is not None:
            cross_checks.append(
                f"Top 10 share: CoinGecko {cg_top10:.1f}% (owners) vs chain {rpc_top10:.1f}% "
                "(token accounts, pool vaults included)."
            )

        # Cross-check 5: market cap and FDV. Market cap counts circulating
        # supply, FDV the total, so market cap above FDV means the figures
        # describe different supplies (often other chains) or one is stale.
        mcap, fdv = research.get("market_cap_usd"), research.get("fdv_usd")
        if mcap and fdv:
            usd = lambda value: format_value({"value": value, "unit": "usd"})
            if mcap > fdv * 1.01:
                notes.append(
                    f"Inconsistent data: market cap ({usd(mcap)}) is larger than FDV ({usd(fdv)}). "
                    "Market cap likely counts supply on other chains or is stale; "
                    "do not compare it with Solana-only figures."
                )
            else:
                cross_checks.append("Market cap is not above FDV, as expected.")

        # Cross-check 6: live price against the latest daily close from pool OHLCV.
        history = reports.get("research", {}).get("history") or {}
        price = research.get("price_usd")
        if history.get("ok"):
            last_close = history["closes"][-1][1]
            if price and last_close:
                gap = abs(price - last_close) / price * 100
                if gap <= self.PRICE_CLOSE_TOLERANCE:
                    cross_checks.append(f"Token price agrees with the latest daily close in its main pool (gap {gap:.1f}%).")
                else:
                    notes.append(f"Token price differs from the latest daily close in its main pool by {gap:.1f}%.")
            drawdown = history.get("drawdown_pct")
            if drawdown is not None and drawdown <= self.DRAWDOWN_WARNING:
                warnings.append(f"Price is {abs(drawdown):.1f}% below its 30-day high.")
            rise = history.get("change_7d_pct")
            if rise is not None and rise >= self.PUMP_WARNING:
                warnings.append(f"Price rose {rise:.1f}% in 7 days; moves this sharp often reverse.")
        else:
            evidence_gaps.append("Price history is not available.")

        # Cross-check 7: can a holder get out? Jupiter sell quotes vs the CoinGecko price.
        exit_report = reports.get("exit") or {}
        quotes = exit_report.get("quotes") or []
        if exit_report.get("error"):
            evidence_gaps.append(f"Exit test could not run: {exit_report['error']}")
        elif quotes:
            reference = next((q for q in quotes if q["size_usd"] == 1_000), quotes[0])
            size = f"${reference['size_usd']:,}"
            if all(q.get("error") for q in quotes):
                warnings.append(
                    f"No sell route: Jupiter found no way to sell even ${quotes[0]['size_usd']:,} "
                    "of this token for a stablecoin, so it may not be sellable."
                )
            elif reference.get("error"):
                warnings.append(f"Exit trap risk: Jupiter found no route to sell {size} of this token for a stablecoin.")
            else:
                received = format_value({"value": reference["received_usd"], "unit": "usd"})
                loss = reference["loss_pct"]
                if loss >= self.EXIT_TRAP:
                    warnings.append(
                        f"Exit trap risk: selling {size} on Jupiter returns {received} ({loss:.2f}% lost to price impact and fees)."
                    )
                elif loss >= self.EXIT_LOSS_WARNING:
                    warnings.append(
                        f"Costly exit: selling {size} on Jupiter returns {received} ({loss:.2f}% lost to price impact and fees)."
                    )
                elif loss <= -5:
                    notes.append(
                        f"Jupiter pays {abs(loss):.2f}% more than the CoinGecko price for a {size} sell; one of the two prices is stale."
                    )
                else:
                    outcome = f"{loss:.2f}% lost" if loss >= 0 else f"{abs(loss):.2f}% above the CoinGecko price"
                    cross_checks.append(
                        f"A {size} sell routes on Jupiter and returns {received} ({outcome}), in line with the CoinGecko price."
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
            "principle": "Finding no issue is not proof of safety.",
        }


class AuditorAgent:
    name = "Auditor Agent"

    def run(self, reports, ledger=None):
        return {
            "agent": self.name,
            "source": "CoinGecko Onchain API + Solana RPC",
            "evidence_count": len(ledger.items) if ledger else None,
            "network": "Solana",
            "checked_at": datetime.now().astimezone().strftime("%d.%m.%Y %H:%M:%S %Z"),
            "agents_reviewed_count": len(reports),
            "agents_reviewed": [
                report.get("agent", key) for key, report in reports.items()
            ],
            "evidence_policy": "Every figure shown has an evidence id pointing to the endpoint it came from.",
        }


class ManagerAgent:
    def __init__(self):
        self.research = ResearchAgent()
        self.liquidity = LiquidityAgent()
        self.security = SecurityAgent()
        self.holders = HolderAgent()
        self.exit = ExitAgent()
        self.skeptic = SkepticAgent()
        self.auditor = AuditorAgent()

    def investigate(self, data):
        data = dict(data)
        ledger = data.setdefault("ledger", EvidenceLedger())
        reports = {}

        def step(name, key, run):
            with tracing.agent_span(name) as span:
                reports[key] = run()
                report = reports[key] if isinstance(reports[key], dict) else {}
                for field in ("status", "assessment", "level", "score"):
                    if isinstance(report.get(field), (str, int, float)):
                        span.set_attribute(f"nexus.{key}.{field}", report[field])
                if key == "skeptic":
                    span.set_attribute("nexus.skeptic.warnings", len(report.get("warnings", [])))
                    span.set_attribute("nexus.skeptic.gaps", len(report.get("evidence_gaps", [])))

        step("Research", "research", lambda: self.research.run(data))
        step("Liquidity", "liquidity", lambda: self.liquidity.run(data))
        step("Security", "security", lambda: self.security.run(data))
        step("Holders", "holders", lambda: self.holders.run(data))
        step("Exit", "exit", lambda: self.exit.run(data))

        # Skeptic independently challenges the specialist reports and
        # cross-checks CoinGecko against the chain.
        step("Skeptic", "skeptic", lambda: self.skeptic.run(reports, data))

        # Auditor records which reports were reviewed.
        step("Auditor", "auditor", lambda: self.auditor.run(reports, ledger))

        # Risk score: points for each warning and gap, so it is fully explained.
        reports["risk"] = risk.score(reports["skeptic"])

        reports["evidence"] = ledger.as_list()
        return reports
