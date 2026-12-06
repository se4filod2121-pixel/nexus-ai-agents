"""Run with: python test_agents.py  (no network, no API key needed)."""
import sys
import types

try:
    import streamlit  # noqa: F401
except ImportError:  # keep tests runnable without Streamlit installed
    sys.modules["streamlit"] = types.ModuleType("streamlit")

from agents import LiquidityAgent, SkepticAgent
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
    assert "Likidite havuzu verisi bulunamadı." not in report["evidence_gaps"], report
    assert any("rezerv verisi incelendi" in c for c in report["cross_checks"]), report


def test_unverified_pools_are_reported_as_such():
    unverified = dict(pool("B", 5000, 10, 100), token_match=False)
    liquidity = LiquidityAgent().run({"pools": [unverified]})
    report = SkepticAgent().run({
        "research": {"findings": {"price_usd": 1, "market_cap_usd": 1}},
        "liquidity": liquidity,
        "security": {"mint_info": {"ok": True}},
    })
    assert any("1 havuz doğrulanamadı" in gap for gap in report["evidence_gaps"]), report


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


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except AssertionError as error:
                failures += 1
                print("FAIL", name, error)
    sys.exit(1 if failures else 0)
