import json
"""Run with: python -m pytest  (no network, no API key needed)."""
import sys
import types

try:
    import streamlit  # noqa: F401
except ImportError:  # keep tests runnable without Streamlit installed
    sys.modules["streamlit"] = types.ModuleType("streamlit")

from agents import HolderAgent, LiquidityAgent, ManagerAgent, SecurityAgent, SkepticAgent
from evidence import EvidenceLedger
from memo import build_context, numbers_in, verify_memo, write_memo
from unittest import mock

import nexus_engine
from nexus_engine import b58encode

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58decode(text):
    number = 0
    for char in text:
        number = number * 58 + ALPHABET.index(char)
    body = number.to_bytes((number.bit_length() + 7) // 8, "big")
    return b"\x00" * (len(text) - len(text.lstrip("1"))) + body


def pool(address, reserve, h6, h24):
    return {
        "address": address, "name": address, "token_match": True,
        "reserve_in_usd": str(reserve),
        "volume_usd": {"h6": str(h6), "h24": str(h24)},
    }


def test_skeptic_sees_verified_pools():
    liquidity = LiquidityAgent().run({"pools": [pool("A", 100000, 20000, 50000)]})
    report = SkepticAgent().run({
        "research": {"findings": {"price_usd": 1, "market_cap_usd": 1}},
        "liquidity": liquidity,
        "security": {"mint_info": {"ok": True}},
    })
    assert "No liquidity pool data found." not in report["evidence_gaps"], report
    assert any("Reserve data reviewed" in c for c in report["cross_checks"]), report


def test_unverified_pools_are_reported_as_such():
    unverified = dict(pool("B", 5000, 10, 100), token_match=False)
    liquidity = LiquidityAgent().run({"pools": [unverified]})
    report = SkepticAgent().run({
        "research": {"findings": {"price_usd": 1, "market_cap_usd": 1}},
        "liquidity": liquidity,
        "security": {"mint_info": {"ok": True}},
    })
    assert any("1 pools could not be verified" in gap for gap in report["evidence_gaps"]), report


def test_ghost_pool_is_flagged_and_excluded():
    ghost = pool("GHOST", 1_028_677_020, 136_178, 2_429_351)  # reserve ~423x daily volume
    clean = pool("CLEAN", 100_000, 20_000, 50_000)
    result = LiquidityAgent().run({"pools": [ghost, clean]})
    flagged = {item["address"] for item in result["flagged_pools"]}
    assert flagged == {"GHOST"}, result["flagged_pools"]
    assert result["reserve_excluding_flagged_usd"] == 100_000
    assert result["total_reported_reserve_usd"] == 1_028_677_020 + 100_000


def test_no_recent_volume_is_flagged():
    stale = pool("STALE", 50_000, 0, 1_000)
    result = LiquidityAgent().run({"pools": [stale]})
    assert result["flagged_pools"], result


def test_volume_sum_ignores_missing_values():
    with_vol = pool("V", 1000, 5, 40)
    without = {"address": "N", "token_match": True, "reserve_in_usd": "1000"}
    result = LiquidityAgent().run({"pools": [with_vol, without]})
    assert result["total_volume_24h_usd"] == 40, result


def test_flagged_pools_make_skeptic_warn():
    liquidity = LiquidityAgent().run({"pools": [pool("GHOST", 1_000_000_000, 0, 1000)]})
    report = SkepticAgent().run({
        "research": {"findings": {"price_usd": 1, "market_cap_usd": 1}},
        "liquidity": liquidity,
        "security": {"mint_info": {"ok": True}},
    })
    assert report["status"] == "REVIEW REQUIRED", report


def test_base58_roundtrip():
    wsol = "So11111111111111111111111111111111111111112"
    assert b58encode(b58decode(wsol)) == wsol
    assert b58encode(bytes(32)) == "1" * 32
    sample = bytes(range(32))
    assert b58decode(b58encode(sample)) == sample


def test_token_volume_dict_is_read():
    from agents import ResearchAgent
    token = {"name": "T", "volume_usd": {"h24": "11535000.5", "h6": "1"}}
    report = ResearchAgent().run({"token": token})
    assert report["findings"]["volume_24h_usd"] == 11535000.5, report


def test_flagged_warnings_are_distinguishable():
    pools = [dict(pool("HWwd82pM8UbLybbBMfCnBKJNikThREAF8nHTh9Jp9g8c", 1_900_000_000, 10, 3_800_000), name="MONERO / SOL"),
             dict(pool("Hoa2tCQvUKQQHyPEtopNZw8ME62fBDkekXwwbWvYQTC", 1_750_000_000, 10, 3_900_000), name="MONERO / SOL")]
    liquidity = LiquidityAgent().run({"pools": pools})
    report = SkepticAgent().run({
        "research": {"findings": {"price_usd": 1, "market_cap_usd": 1}},
        "liquidity": liquidity,
        "security": {"mint_info": {"ok": True}},
    })
    assert len(set(report["warnings"])) == 2, report["warnings"]


def test_largest_share_ignores_flagged_pools():
    pools = [
        pool("clean_big", 3_000_000, 50_000, 200_000),
        pool("clean_small", 1_000_000, 20_000, 80_000),
        pool("ghost", 900_000_000, 0, 1_000),
    ]
    liquidity = LiquidityAgent().run({"pools": pools})
    assert round(liquidity["largest_pool_share_percent"], 1) == 75.0, liquidity


def test_pools_by_volume_sets_token_match():
    mint = "MINTaddr"
    payload = {"data": [
        {"attributes": {"name": "A / B", "address": "p1"},
         "relationships": {"base_token": {"data": {"id": f"solana_{mint}"}},
                           "quote_token": {"data": {"id": "solana_USDC"}}}},
        {"attributes": {"name": "C / D", "address": "p2"},
         "relationships": {"base_token": {"data": {"id": "solana_C"}},
                           "quote_token": {"data": {"id": "solana_D"}}}},
    ]}
    response = mock.Mock(status_code=200)
    response.json.return_value = payload
    with mock.patch.object(nexus_engine.requests, "get", return_value=response) as get:
        pools = nexus_engine.fetch_pools_by_volume(mint, "key")
    assert get.call_args.kwargs["params"]["sort"] == "h24_volume_usd_desc"
    assert [p["token_match"] for p in pools] == [True, False], pools


def _authority_reports(mint_address, symbol):
    mint_info = {"ok": True, "mint_authority": "A", "freeze_authority": "B",
                 "initialized": True}
    data = {"mint": mint_address, "token": {"symbol": symbol}, "mint_info": mint_info}
    security = SecurityAgent().run(data)
    skeptic = SkepticAgent().run({
        "research": {"findings": {"price_usd": 1, "market_cap_usd": 1}},
        "liquidity": {"pools": []},
        "security": security,
    })
    return security, skeptic


def test_known_stablecoin_authority_is_context_not_warning():
    security, skeptic = _authority_reports(
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "USDC")
    assert security["assessment"] == "ISSUER-CONTROLLED STABLECOIN"
    assert security["context"]
    assert not any("authority" in w for w in skeptic["warnings"]), skeptic
    assert skeptic["notes"], skeptic


def test_copycat_symbol_still_warns():
    security, skeptic = _authority_reports("FakeMint1111111111111111111111111", "USDC")
    assert security["assessment"] == "REVIEW REQUIRED"
    assert "Mint authority is active." in skeptic["warnings"]
    assert skeptic["status"] == "REVIEW REQUIRED"


def test_holder_agent_flags_concentration_and_records_evidence():
    ledger = EvidenceLedger()
    report = HolderAgent().run({
        "ledger": ledger,
        "token_info": {"holders": {"count": 1200, "distribution_percentage": {"top_10": "72.5"}},
                       "developer_holding_percentage": "8"},
        "top_holders": [{"percentage": "31.0"}, {"percentage": "12.0"}],
    })
    assert report["top10_pct"] == 72.5
    assert len(report["flags"]) == 3, report["flags"]
    item = ledger.get(report["evidence"]["top10_pct"])
    assert item["value"] == 72.5 and item["unit"] == "pct" and "info" in item["source"]


def test_wallet_check_leaves_the_checked_wallet_out_of_concentration():
    report = HolderAgent().run({
        "ledger": EvidenceLedger(),
        "viewer": "EXCHANGE",
        "token_info": {"holders": {"count": 9000, "distribution_percentage": {"top_10": "62.0"}}},
        "top_holders": [{"address": "EXCHANGE", "percentage": "48.6"}, {"address": "B", "percentage": "6.0"}],
    })
    assert report["own_pct"] == 48.6
    assert report["largest_holder_pct"] == 6.0
    assert round(report["top10_pct"], 1) == 13.4
    assert report["flags"] == [], report["flags"]
    assert "This wallet itself holds 48.6%" in report["note"]


def test_skeptic_catches_authority_mismatch_between_coingecko_and_chain():
    mint_info = {"ok": True, "mint_authority": None, "freeze_authority": "F", "decimals": 6,
                 "supply_raw": 1_000_000_000}
    data = {"mint": "X", "token": {"normalized_total_supply": "1000"},
            "mint_info": mint_info, "token_info": {"mint_authority": "no", "freeze_authority": "no"}}
    security = SecurityAgent().run(data)
    report = SkepticAgent().run({
        "research": {"findings": {"price_usd": 1, "market_cap_usd": 1, "decimals": 6}},
        "liquidity": {"pools": []}, "security": security, "holders": {},
    }, data)
    assert any("Freeze authority: CoinGecko reports 'no'" in w for w in report["warnings"]), report
    assert any("Mint authority: CoinGecko and the chain agree" in c for c in report["cross_checks"])
    assert any("Total supply matches" in c for c in report["cross_checks"])


def test_thin_new_pool_is_warned():
    pools = [dict(pool("p1", 3_000, 500, 900), pool_created_at="2099-01-01T00:00:00Z")]
    liquidity = LiquidityAgent().run({"pools": pools})
    liquidity["oldest_pool_age_days"] = 0.01
    report = SkepticAgent().run({
        "research": {"findings": {"price_usd": 1, "market_cap_usd": 1}},
        "liquidity": liquidity, "security": {"mint_info": {"ok": True}}, "holders": {},
    })
    assert any(w.startswith("Thin liquidity") for w in report["warnings"]), report
    assert any(w.startswith("Newly listed") for w in report["warnings"]), report


def test_manager_returns_ledger_with_sources():
    reports = ManagerAgent().investigate({
        "mint": "M", "token": {"price_usd": "2.5", "market_cap_usd": "1000"},
        "pools": [pool("p1", 100_000, 5_000, 20_000)], "mint_info": {"ok": False},
    })
    labels = {item["label"]: item for item in reports["evidence"]}
    assert labels["Price (USD)"]["value"] == 2.5
    assert all(item["source"] for item in reports["evidence"])
    assert reports["auditor"]["evidence_count"] == len(reports["evidence"])


def test_numbers_in_reads_suffixes_and_percentages():
    values = [v for _, v in numbers_in("Price $1.31M, share 40.78%, 1,015,168 holders, 3.5K")]
    assert values == [1.31e6, 40.78, 1015168, 3500]


def test_verifier_rejects_made_up_numbers_and_unknown_ids():
    reports = ManagerAgent().investigate({
        "mint": "M", "token": {"price_usd": "2.5", "market_cap_usd": "1310000"},
        "pools": [], "mint_info": {"ok": False},
    })
    context = build_context(reports)
    memo = {"verdict": "REVIEW_REQUIRED", "headline": "x", "points": [
        {"text": "Market cap is $1.31M.", "citations": ["E2"]},
        {"text": "Market cap is $9.9M.", "citations": ["E2"]},
        {"text": "Price is $2.50.", "citations": ["E99"]},
        {"text": "Looks fine.", "citations": []},
    ]}
    checked = verify_memo(memo, context)
    assert [p["text"] for p in checked["points"]] == ["Market cap is $1.31M."]
    assert len(checked["rejected_points"]) == 3
    assert checked["grounding_score"] == 25.0


def test_rule_based_memo_is_fully_grounded(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    reports = ManagerAgent().investigate({
        "mint": "M",
        "token": {"price_usd": "0.5", "market_cap_usd": "5000000", "volume_usd": {"h24": "250000"}, "decimals": 6},
        "pools": [pool("p1", 2_000_000, 40_000, 200_000), pool("p2", 3_000, 500, 900)],
        "mint_info": {"ok": True, "mint_authority": "A", "decimals": 6},
        "token_info": {"holders": {"count": 900, "distribution_percentage": {"top_10": "61.2"}}},
    })
    memo = write_memo(reports)
    assert memo["author"] == "Deterministic writer (no LLM)"
    assert memo["verdict"] == "HIGH_RISK"
    assert memo["rejected_points"] == [], memo["rejected_points"]
    assert memo["grounding_score"] == 100.0


def test_scout_brief_ranks_and_cites(monkeypatch):
    import scout
    from datetime import datetime, timezone

    def fake_investigate(mint, **kwargs):
        verdict = "HIGH_RISK" if mint == "risky" else "LOW_RISK_SIGNALS"
        return {
            "ok": True,
            "reports": {"research": {"findings": {"name": mint.title(), "symbol": mint.upper()}}},
            "memo": {
                "verdict": verdict, "headline": "h", "author": "Rule-based writer",
                "points": [{"text": "Thin liquidity.", "citations": ["F1"]}],
                "rejected_points": [], "grounding_score": 100.0,
            },
        }

    pools = [
        {"name": n, "token": n, "pool_address": "p", "created_at": "t", "reserve_usd": "1"}
        for n in ("calm", "So11111111111111111111111111111111111111112", "risky", "calm")
    ]
    monkeypatch.setattr(scout, "fetch_new_pools", lambda limit, kind: pools)
    monkeypatch.setattr(scout, "investigate", fake_investigate)
    results = scout.scout(limit=5)
    assert [r["pool"]["token"] for r in results] == ["risky", "calm"]  # SOL skipped, deduped, ranked
    brief = scout.write_brief(results, datetime.now(timezone.utc))
    assert "Thin liquidity. [F1]" in brief and "HIGH_RISK" in brief


def test_flagged_minor_pool_is_a_note_not_a_warning():
    big = pool("BIG", 1_000_000, 20_000, 500_000)
    quiet_small = pool("SMALL", 10_000, 0, 1_000)    # 1% of reserves, no 6h volume
    quiet_large = pool("LARGE", 900_000, 0, 1_000)   # about half the reserves, no 6h volume
    base = {"research": {"findings": {"price_usd": 1, "market_cap_usd": 1}},
            "security": {"mint_info": {"ok": True}}}

    report = SkepticAgent().run({**base, "liquidity": LiquidityAgent().run({"pools": [big, quiet_small]})})
    assert not any("SMALL" in w for w in report["warnings"]), report
    assert any("SMALL" in n and "1.0% of verified reserves" in n for n in report["notes"]), report

    report = SkepticAgent().run({**base, "liquidity": LiquidityAgent().run({"pools": [big, quiet_large]})})
    assert any("LARGE" in w for w in report["warnings"]), report


def test_turkish_translation_keeps_numbers():
    from i18n import tr, translator
    assert translator("en")("Holders") == "Holders"
    assert tr("Holders") == "Sahipler"
    text = "Thin liquidity: unflagged pools hold $1,149 in reserves (below $50,000); a modest sell can move the price sharply."
    out = tr(text)
    assert out != text and "$1,149" in out and "$50,000" in out
    assert tr("Newly listed: the oldest verified pool is 2 minutes old.").endswith("2 dakika önce açıldı.")
    combined = ("Cross-checks between CoinGecko and the Solana chain: Reserve data reviewed for 10 matched pools; "
                "Mint authority: CoinGecko and the chain agree (revoked).")
    assert tr(combined) == ("CoinGecko ile Solana zinciri karşılaştırmaları: 10 eşleşen havuzun rezerv verisi incelendi; "
                            "Mint yetkisi: CoinGecko ve zincir aynı bilgiyi veriyor (iptal edilmiş).")
    assert tr("Something the translator has never seen.") == "Something the translator has never seen."


def _history(closes):
    return {"ok": True, "pool": "P", "closes": [(86400 * i, c) for i, c in enumerate(closes)]}


def test_price_history_figures_and_warnings():
    from agents import ResearchAgent
    data = {"token": {"price_usd": "1.0", "market_cap_usd": "200", "fdv_usd": "100"},
            "price_history": _history([0.1] * 23 + [4.0] * 3 + [0.2] * 4 + [1.0]),
            "ledger": __import__("evidence").EvidenceLedger()}
    research = ResearchAgent().run(data)
    history = research["history"]
    assert history["days"] == 31
    assert round(history["change_7d_pct"]) == round((1.0 / 4.0 - 1) * 100)
    assert round(history["change_30d_pct"]) == 900
    assert round(history["drawdown_pct"]) == -75
    report = SkepticAgent().run({"research": research, "liquidity": {}, "security": {"mint_info": {"ok": True}}})
    assert any("below its 30-day high" in w for w in report["warnings"]), report
    assert any(n.startswith("Inconsistent data: market cap ($200.00) is larger than FDV ($100.00)") for n in report["notes"])
    assert any("latest daily close" in c for c in report["cross_checks"]), report


def test_sharp_rise_is_a_warning_and_missing_history_is_a_gap():
    from agents import ResearchAgent
    from evidence import EvidenceLedger
    research = ResearchAgent().run({"token": {"price_usd": "5"}, "ledger": EvidenceLedger(),
                                    "price_history": _history([1.0] * 24 + [5.0] * 7)})
    report = SkepticAgent().run({"research": research, "liquidity": {}, "security": {"mint_info": {"ok": True}}})
    assert any("rose 400.0% in 7 days" in w for w in report["warnings"]), report
    research = ResearchAgent().run({"token": {"price_usd": "5"}, "ledger": EvidenceLedger(), "price_history": None})
    report = SkepticAgent().run({"research": research, "liquidity": {}, "security": {"mint_info": {"ok": True}}})
    assert "Price history is not available." in report["evidence_gaps"]


def test_radar_row_summarises_an_investigation():
    from radar_view import _row, _age
    result = {
        "pool": {"token": "MINT", "name": "X / SOL"}, "source": "new",
        "reports": {
            "research": {"findings": {"symbol": "x", "name": "X"}, "history": {"change_7d_pct": 12.0}},
            "liquidity": {"reserve_excluding_flagged_usd": 1000.0, "total_volume_24h_usd": 500.0, "oldest_pool_age_days": 0.01},
            "skeptic": {"warnings": ["a", "b"]},
        },
        "memo": {"verdict": "HIGH_RISK", "grounding_score": 100.0},
    }
    row = _row(result)
    assert row["symbol"] == "X" and row["turnover"] == 0.5 and row["warnings"] == 2 and row["verdict"] == "HIGH_RISK"
    assert _age(0.01, None) == "14m" and _age(0.5, None) == "12h" and _age(3, None) == "3d"


def test_risk_score_is_the_sum_of_explained_factors():
    import risk
    result = risk.score({
        "warnings": [
            "No sell route: Jupiter found no way to sell even $100 of this token for a stablecoin, so it may not be sellable.",
            "Thin liquidity: unflagged pools hold $411 in reserves (below $50,000); a modest sell can move the price sharply.",
            "Newly listed: the oldest verified pool is 1 minute old.",
        ],
        "evidence_gaps": ["a", "b", "c", "d", "e", "f"],
    })
    assert result["factors"][0]["factor"] == "Cannot be sold"
    assert result["score"] == 45 + 20 + 10 + 15 and result["band"] == "CRITICAL"
    assert risk.score({"warnings": [], "evidence_gaps": []}) == {"score": 0, "band": "LOW", "factors": []}


def test_exit_agent_and_skeptic_exit_checks():
    from agents import ExitAgent
    from evidence import EvidenceLedger

    def run(quotes):
        data = {"ledger": EvidenceLedger(), "exit_quotes": {"ok": True, "quotes": quotes}}
        exit_report = ExitAgent().run(data)
        skeptic = SkepticAgent().run({"research": {"findings": {}}, "liquidity": {}, "exit": exit_report,
                                      "security": {"mint_info": {"ok": True}}})
        return exit_report, skeptic

    def q(size, received=None, error=None):
        return {"size_usd": size, "received_usd": received, "error": error,
                "loss_pct": None if received is None else (1 - received / size) * 100}

    report, skeptic = run([q(100, 99.5), q(1_000, 993.0), q(10_000, 9_890.0)])
    assert report["status"] == "SELLABLE"
    assert any("returns $993.00 (0.70% lost)" in c for c in skeptic["cross_checks"]), skeptic
    report, skeptic = run([q(100, 92.0), q(1_000, 640.0), q(10_000, 1_500.0)])
    assert report["status"] == "HIGH EXIT COST"
    assert any(w.startswith("Exit trap risk: selling $1,000 on Jupiter returns $640.00") for w in skeptic["warnings"])
    report, skeptic = run([q(100, error="No routes found"), q(1_000, error="No routes found")])
    assert report["status"] == "NO SELL ROUTE" and any("No sell route" in w for w in skeptic["warnings"])


def test_wallet_scan_prices_ranks_and_flags_unpriced(monkeypatch):
    import wallet
    owner = "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1"
    monkeypatch.setattr(wallet, "fetch_wallet_tokens", lambda o: {"ok": True, "tokens": {"A": 10, "B": 1000, "SPAM": 5, "DUST": 1}})
    monkeypatch.setattr(wallet, "fetch_token_prices", lambda mints: {"A": 2.0, "B": 0.5, "DUST": 0.1})
    calls = []

    def fake_investigate(mint, **kwargs):
        calls.append((mint, kwargs["exit_sizes"]))
        return {"ok": True, "reports": {}, "memo": {}}

    monkeypatch.setattr(wallet, "investigate", fake_investigate)
    result = wallet.scan_wallet(owner)
    assert [h["mint"] for h in result["holdings"]] == ["B", "A"]          # by value: $500, $20
    assert ("B", (500,)) in calls and ("A", (20,)) in calls                # exit test sized to the position
    assert [u["mint"] for u in result["unpriced"]] == ["SPAM"]
    assert [d["mint"] for d in result["dust"]] == ["DUST"]
    assert result["total_usd"] == 520.1
    assert wallet.scan_wallet("not an address")["ok"] is False


def test_rule_memo_puts_the_most_serious_warning_first(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from memo import write_memo
    reports = {"evidence": [], "skeptic": {"status": "REVIEW REQUIRED", "warnings": [
        "Newly listed: the oldest verified pool is 2 minutes old.",
        "Pool X (abc) flagged: Reserve reported but no 24h volume.",
        "Thin liquidity: unflagged pools hold $10 in reserves (below $50,000); a modest sell can move the price sharply.",
        "No sell route: Jupiter found no way to sell even $100 of this token for a stablecoin, so it may not be sellable.",
    ], "evidence_gaps": [], "cross_checks": [], "notes": []}}
    memo = write_memo(reports)
    assert memo["points"][0]["text"].startswith("No sell route")
    assert memo["verdict"] == "HIGH_RISK"


def test_safe_error_hides_rpc_key(monkeypatch):
    import nexus_engine
    url = "https://mainnet.helius-rpc.com/?api-key=00000000-test-key"
    monkeypatch.setenv("SOLANA_RPC_URL", url)
    message = f"429 Client Error: Too Many Requests for url: {url}"
    shown = nexus_engine.safe_error(Exception(message))
    assert "test-key" not in shown and "<Solana RPC>" in shown
    monkeypatch.delenv("SOLANA_RPC_URL")
    shown = nexus_engine.safe_error(Exception("failed for url: https://x.example/rpc?api-key=abc123&x=1"))
    assert "abc123" not in shown and "api-key=***" in shown


def _snap(mint, band, price=1.0, reserve=1000.0, sellable=True, scanned="2026-12-07T00:00:00+00:00"):
    return {"mint": mint, "symbol": mint.upper(), "source": "new", "scanned_at": scanned, "verdict": "HIGH_RISK",
            "score": 80, "band": band, "price_usd": price, "reserve_usd": reserve, "decimals": 6, "sellable": sellable}


def test_track_classify():
    import track
    assert track.classify(_snap("a", "HIGH"), {"ok": False, "listed": False}, None)[0] == "COLLAPSED"
    assert track.classify(_snap("a", "HIGH"), {"ok": True, "price_usd": 0.05, "reserve_usd": 900}, True)[:2] == ("COLLAPSED", "price -95%")
    assert track.classify(_snap("a", "HIGH"), {"ok": True, "price_usd": 0.9, "reserve_usd": 50}, True)[0] == "COLLAPSED"
    assert track.classify(_snap("a", "HIGH"), {"ok": True, "price_usd": 0.9, "reserve_usd": 900}, False)[0] == "COLLAPSED"
    assert track.classify(_snap("a", "HIGH", sellable=False), {"ok": True, "price_usd": 0.9, "reserve_usd": 900}, False)[0] == "STUCK"
    assert track.classify(_snap("a", "HIGH", sellable=False), {"ok": True, "price_usd": 0.9, "reserve_usd": 900}, True)[0] == "HELD"
    assert track.classify(_snap("a", "HIGH"), {"ok": True, "price_usd": 0.4, "reserve_usd": None}, True)[0] == "FELL"


def test_track_follow_up_and_summary():
    from datetime import datetime, timezone
    import track
    snaps = [_snap("old1", "CRITICAL"), _snap("old2", "LOW"), _snap("fresh", "HIGH", scanned="2026-12-08T06:00:00+00:00")]
    states = {"old1": {"ok": True, "price_usd": 0.01, "reserve_usd": 10, "decimals": 6},
              "old2": {"ok": True, "price_usd": 1.2, "reserve_usd": 1100, "decimals": 6}}
    now = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)
    added, outcomes = track.follow_up(
        now=now, snapshots=snaps, outcomes=[], state_fn=lambda m: states[m],
        exit_fn=lambda *a: {"ok": True, "quotes": [{"size_usd": 1000}]}, save=False)
    assert [o["mint"] for o in added] == ["old1", "old2"]          # "fresh" is under 24 h old
    assert added[0]["outcome"] == "COLLAPSED" and added[1]["outcome"] == "HELD"
    again, _ = track.follow_up(now=now, snapshots=snaps, outcomes=outcomes, state_fn=lambda m: 1 / 0, save=False)
    assert again == []                                              # each token is checked once
    s = track.summary(outcomes, snaps)
    assert s["flagged"]["collapsed_pct"] == 100.0 and s["others"]["collapsed_pct"] == 0.0
    assert s["waiting"] == 1 and s["tracked"] == 3


def test_wallet_exit_test_is_capped_for_large_positions(monkeypatch):
    import wallet
    sizes = []
    monkeypatch.setattr(wallet, "fetch_wallet_tokens", lambda o: {"ok": True, "tokens": {"BIG": 1_000_000, "SMALL": 10}})
    monkeypatch.setattr(wallet, "fetch_token_prices", lambda mints: {"BIG": 1.0, "SMALL": 2.0})
    monkeypatch.setattr(wallet, "investigate", lambda mint, **kw: sizes.append((mint, kw["exit_sizes"])) or {"ok": True})
    result = wallet.scan_wallet("9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM", workers=1)
    assert dict(sizes) == {"BIG": (wallet.EXIT_CAP_USD,), "SMALL": (20,)}
    capped = {h["mint"]: h["exit_capped"] for h in result["holdings"]}
    assert capped == {"BIG": True, "SMALL": False}


def test_readme_track_record_block_is_replaced_between_markers(tmp_path):
    import track
    group = {"tokens": 4, "bad_pct": 75.0, "collapsed": 1, "fell": 1, "stuck": 1, "held": 1,
             "median_price_change_pct": -60.0}
    s = {"flagged": group, "others": {**group, "bad_pct": 25.0}, "checked": 8, "waiting": 2,
         "first_scan": "2026-12-07T21:24:30+00:00"}
    readme = tmp_path / "README.md"
    readme.write_text(f"intro\n{track.README_START}\nold\n{track.README_END}\nrest\n", encoding="utf-8")
    assert track.update_readme(readme, s)
    text = readme.read_text(encoding="utf-8")
    assert "old" not in text and text.startswith("intro\n") and text.endswith("rest\n")
    assert "| HIGH or CRITICAL | 4 | **75%** | 1 / 1 / 1 / 1 | -60% |" in text


def test_track_median_price_change_skips_unsellable_tokens():
    import track
    rows = [{"outcome": "STUCK", "price_change_pct": 0.0}, {"outcome": "STUCK", "price_change_pct": 0.0},
            {"outcome": "FELL", "price_change_pct": -70.0}]
    assert track._group(rows)["median_price_change_pct"] == -70.0


def _memo_reports():
    return ManagerAgent().investigate({
        "mint": "M",
        "token": {"price_usd": "0.5", "market_cap_usd": "5000000", "volume_usd": {"h24": "250000"}, "decimals": 6},
        "pools": [pool("p1", 2_000_000, 40_000, 200_000)],
        "mint_info": {"ok": True, "mint_authority": "A", "decimals": 6},
    })


class _FakeGemini:
    """Stands in for google.genai.Client; returns a memo with one made-up number."""
    def __init__(self, text):
        self.text = text
        self.models = self

    def generate_content(self, model, contents, config):
        assert config.response_mime_type == "application/json"
        return types.SimpleNamespace(text=self.text, model_version="gemini-test")


def test_gemini_memo_is_verified_and_made_up_numbers_rejected(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    reports = _memo_reports()
    context = build_context(reports)
    price = next(e for e in context["evidence"] if e["label"] == "Price (USD)")
    answer = json.dumps({
        "verdict": "REVIEW_REQUIRED", "headline": "Check the authority.",
        "points": [
            {"text": f"Price is {price['display']}.", "citations": [price["id"]]},
            {"text": "Liquidity is $9.99M.", "citations": [price["id"]]},
        ],
    })
    from google import genai
    monkeypatch.setattr(genai, "Client", lambda api_key: _FakeGemini(answer))
    memo = write_memo(reports)
    assert memo["author"] == "Gemini (gemini-test)"
    assert len(memo["points"]) == 1
    assert "$9.99M" in memo["rejected_points"][0]["problems"][0]
    assert memo["grounding_score"] == 50.0


def test_gemini_bad_json_falls_back_to_rules(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    from google import genai
    monkeypatch.setattr(genai, "Client", lambda api_key: _FakeGemini("not json"))
    memo = write_memo(_memo_reports())
    assert memo["author"] == "Deterministic writer (no LLM)"
    assert "not valid JSON" in memo["fallback_reason"]


def test_tracing_is_off_without_dsn(monkeypatch):
    import tracing
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    monkeypatch.setattr(tracing, "_enabled", False)
    assert tracing.init("test") is False
    with tracing.agent_span("X") as span:
        span.set_attribute("a", 1)  # no-op, no error


def test_traces_show_agents_tools_and_rejected_points(monkeypatch):
    """With a DSN, one investigation is one trace: agents, fetches, memo, verifier."""
    import sentry_sdk
    import tracing
    import pipeline

    sent = []

    class Capture(sentry_sdk.transport.Transport):
        def capture_envelope(self, envelope):
            sent.append(envelope)

    monkeypatch.setenv("SENTRY_DSN", "https://key@o0.ingest.sentry.io/0")
    monkeypatch.setattr(tracing, "_enabled", False)
    original_init = sentry_sdk.init
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: original_init(transport=Capture, **kw))
    assert tracing.init("test")

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(pipeline, "fetch_token_data", lambda mint: {
        "ok": True, "token": {"price_usd": "0.5", "decimals": 6}, "pools": [pool("p1", 2_000_000, 40_000, 200_000)]})
    monkeypatch.setattr(pipeline, "verify_pool_membership", lambda mint, pools: pools)
    monkeypatch.setattr(pipeline, "fetch_solana_mint_info", lambda mint: {"ok": False})
    for name in ("fetch_exit_quotes", "fetch_price_history",
                 "fetch_token_info", "fetch_top_holders", "fetch_largest_accounts"):
        monkeypatch.setattr(pipeline, name, lambda *a, **k: None)
    try:
        assert pipeline.investigate("M")["ok"]
        sentry_sdk.flush()
    finally:
        sentry_sdk.get_client().close()
        monkeypatch.setattr(tracing, "_enabled", False)

    payload = b"".join(item.get_bytes() for env in sent for item in env.items).decode()
    for name in ("invoke_agent NEXUS", "invoke_agent Skeptic", "invoke_agent Memo",
                 "execute_tool coingecko_token_data", "execute_tool verify_memo",
                 "nexus.memo.grounding_score"):
        assert name in payload, name


def test_bad_dsn_turns_tracing_off_instead_of_crashing(monkeypatch, capsys):
    import tracing
    monkeypatch.setattr(tracing, "_enabled", False)
    for value in ("not-a-dsn", "https://bad dsn"):
        monkeypatch.setenv("SENTRY_DSN", value)
        assert tracing.init("test") is False
    assert "tracing is off" in capsys.readouterr().out


def test_quoted_dsn_is_accepted(monkeypatch):
    import sentry_sdk
    import tracing
    monkeypatch.setattr(tracing, "_enabled", False)
    seen = {}
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: seen.update(kw))
    monkeypatch.setenv("SENTRY_DSN", '"https://key@o0.ingest.de.sentry.io/1"')
    assert tracing.init("test")
    assert seen["dsn"] == "https://key@o0.ingest.de.sentry.io/1"
    monkeypatch.setattr(tracing, "_enabled", False)


class _FlakyGemini:
    """Fails with the given API errors first, then answers."""
    def __init__(self, failures, text):
        self.failures = list(failures)
        self.text = text
        self.calls = 0
        self.models = self

    def generate_content(self, model, contents, config):
        self.calls += 1
        if self.failures:
            raise self.failures.pop(0)
        return types.SimpleNamespace(text=self.text, model_version="gemini-test")


def _gemini_error(code, retry_delay=None):
    from google.genai import errors
    body = {"error": {"code": code, "message": "busy", "status": "X", "details": []}}
    if retry_delay:
        body["error"]["details"].append({"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": retry_delay})
    cls = errors.ClientError if code < 500 else errors.ServerError
    return cls(code, body)


def test_gemini_retries_rate_limits_with_the_api_delay(monkeypatch):
    import memo as memo_module
    from google import genai
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    waits = []
    monkeypatch.setattr(memo_module, "_sleep", waits.append)
    answer = json.dumps({"verdict": "REVIEW_REQUIRED", "headline": "h", "points": []})
    fake = _FlakyGemini([_gemini_error(429, "7s"), _gemini_error(503)], answer)
    monkeypatch.setattr(genai, "Client", lambda api_key: fake)
    memo = write_memo(_memo_reports())
    assert memo["author"] == "Gemini (gemini-test)"
    assert fake.calls == 3 and memo["model_attempts"] == 3
    assert waits[0] == 7.5 and 4 <= waits[1] < 5


def test_gemini_gives_up_after_the_retries(monkeypatch):
    import memo as memo_module
    from google import genai
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(memo_module, "_sleep", lambda s: None)
    fake = _FlakyGemini([_gemini_error(429)] * 10, "{}")
    monkeypatch.setattr(genai, "Client", lambda api_key: fake)
    memo = write_memo(_memo_reports())
    assert memo["author"] == "Deterministic writer (no LLM)"
    assert "rate limit" in memo["fallback_reason"]
    assert fake.calls == 1 + memo_module.GEMINI_RETRIES


def test_gemini_does_not_retry_a_bad_request(monkeypatch):
    import memo as memo_module
    from google import genai
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(memo_module, "_sleep", lambda s: None)
    fake = _FlakyGemini([_gemini_error(404)], "{}")
    monkeypatch.setattr(genai, "Client", lambda api_key: fake)
    memo = write_memo(_memo_reports())
    assert fake.calls == 1 and "404" in memo["fallback_reason"]
