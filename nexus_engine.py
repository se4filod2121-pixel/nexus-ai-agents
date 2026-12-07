import base64
import os

import requests
import streamlit as st

try:  # read COINGECKO_API_KEY etc. from a local .env file when present
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_URL = "https://pro-api.coingecko.com/api/v3"

_B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58encode(data: bytes) -> str:
    """Base58 encoding without an extra dependency."""
    number = int.from_bytes(data, "big")
    encoded = ""
    while number > 0:
        number, remainder = divmod(number, 58)
        encoded = _B58_ALPHABET[remainder] + encoded
    leading_zeros = len(data) - len(data.lstrip(b"\x00"))
    return "1" * leading_zeros + encoded


def get_api_key():
    key = os.getenv("COINGECKO_API_KEY", "").strip()
    if not key:
        try:
            key = st.secrets.get("COINGECKO_API_KEY", "")
        except Exception:
            pass
    return key.strip() if key else None

MAX_POOLS = 10


def fetch_pools_by_volume(mint, key, limit=MAX_POOLS):
    """Return the token's pools sorted by 24h volume, or None on failure.

    Each pool gets token_match from the base/quote relationships in the same
    response, so no extra per-pool request is needed to verify membership.
    """
    try:
        response = requests.get(
            f"{BASE_URL}/onchain/networks/solana/tokens/{mint}/pools",
            headers={"x-cg-pro-api-key": key},
            params={"sort": "h24_volume_usd_desc", "page": 1},
            timeout=20
        )
        if response.status_code != 200:
            return None

        pools = []
        for item in response.json().get("data", [])[:limit]:
            pool = dict(item.get("attributes", {}))
            relationships = item.get("relationships", {})
            token_ids = {
                (relationships.get(side, {}).get("data") or {}).get("id", "").split("_")[-1]
                for side in ("base_token", "quote_token")
            }
            token_ids.discard("")
            dex = (relationships.get("dex", {}).get("data") or {}).get("id")
            if dex:
                pool["dex"] = dex
            pool["token_match"] = True if mint in token_ids else (
                False if len(token_ids) >= 2 else None
            )
            pools.append(pool)
        return pools
    except (requests.RequestException, ValueError):
        return None


def fetch_token_data(mint):
    key = get_api_key()

    if not key:
        return {
            "ok": False,
            "error": "CoinGecko API key is not set (COINGECKO_API_KEY)."
        }

    url = f"{BASE_URL}/onchain/networks/solana/tokens/{mint}"

    try:
        response = requests.get(
            url,
            headers={"x-cg-pro-api-key": key},
            params={"include": "top_pools"},
            timeout=20
        )

        if response.status_code != 200:
            return {
                "ok": False,
                "error": f"CoinGecko API returned HTTP {response.status_code}"
            }

        payload = response.json()
        token = payload.get("data", {}).get("attributes", {})

        # top_pools on the token endpoint can surface thin pools with inflated
        # reserves; prefer the pool list sorted by 24h volume.
        pools = fetch_pools_by_volume(mint, key)
        if pools is None:
            pools = [
                item.get("attributes", {})
                for item in payload.get("included", [])
                if item.get("type") == "pool"
            ]

        return {
            "ok": True,
            "token": token,
            "pools": pools
        }

    except requests.RequestException as error:
        return {"ok": False, "error": str(error)}


ONCHAIN_BASE = f"{BASE_URL}/onchain/networks/solana"
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"


def rpc_url():
    """Public mainnet RPC by default; set SOLANA_RPC_URL for a private one."""
    return os.getenv("SOLANA_RPC_URL", "").strip() or "https://api.mainnet-beta.solana.com"


def _rpc(method, params):
    response = requests.post(
        rpc_url(),
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    if "error" in payload:
        raise ValueError(payload["error"].get("message", "RPC error"))
    return payload.get("result")


def _coingecko_get(path, key, params=None):
    response = requests.get(
        f"{ONCHAIN_BASE}{path}",
        headers={"x-cg-pro-api-key": key},
        params=params or {},
        timeout=20,
    )
    if response.status_code != 200:
        return None
    data = response.json().get("data")
    # Some endpoints answer with an empty list when there is nothing to report.
    return data.get("attributes") if isinstance(data, dict) else None


def fetch_token_info(mint):
    """GeckoTerminal score, holder distribution and CoinGecko's own security flags."""
    key = get_api_key()
    if not key:
        return None
    try:
        return _coingecko_get(f"/tokens/{mint}/info", key)
    except (requests.RequestException, ValueError):
        return None


def fetch_top_holders(mint):
    key = get_api_key()
    if not key:
        return None
    try:
        attributes = _coingecko_get(f"/tokens/{mint}/top_holders", key)
        return attributes.get("holders") if attributes else None
    except (requests.RequestException, ValueError):
        return None


def fetch_largest_accounts(mint):
    """Top token accounts and total supply straight from Solana RPC.

    Used to cross-check CoinGecko's holder figures against the chain. Token
    accounts are not owners: one owner can hold several accounts, and pool
    vaults show up here as large accounts.
    """
    try:
        accounts = (_rpc("getTokenLargestAccounts", [mint, {"commitment": "confirmed"}]) or {}).get("value", [])
        supply = (_rpc("getTokenSupply", [mint, {"commitment": "confirmed"}]) or {}).get("value", {})
        total = float(supply.get("uiAmountString") or 0)
        if total <= 0:
            return {"ok": False, "error": "Token supply is zero or unavailable."}
        shares = [
            float(item.get("uiAmountString") or 0) / total * 100
            for item in accounts
        ]
        return {
            "ok": True,
            "supply": total,
            "accounts": [
                {"address": item.get("address"), "share_pct": share}
                for item, share in zip(accounts, shares)
            ],
            "top10_share_pct": sum(shares[:10]),
        }
    except (requests.RequestException, ValueError, TypeError) as error:
        return {"ok": False, "error": str(error)}


def fetch_token2022_extensions(mint):
    """Names of Token-2022 extensions on the mint (empty for classic SPL tokens)."""
    try:
        value = (_rpc("getAccountInfo", [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}]) or {}).get("value") or {}
        info = value.get("data", {}).get("parsed", {}).get("info", {})
        return [ext.get("extension") for ext in info.get("extensions", []) if ext.get("extension")]
    except (requests.RequestException, ValueError, AttributeError):
        return []


def fetch_solana_mint_info(mint):
    rpc_endpoint = rpc_url()

    try:
        response = requests.post(
            rpc_endpoint,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getAccountInfo",
                "params": [
                    mint,
                    {"encoding": "base64", "commitment": "confirmed"}
                ]
            },
            timeout=20
        )
        response.raise_for_status()
        result = response.json().get("result", {}).get("value")

        if not result:
            return {"ok": False, "error": "Mint account not found."}

        raw = base64.b64decode(result["data"][0])

        if len(raw) < 82:
            return {"ok": False, "error": "Mint data could not be read."}

        def read_authority(offset):
            option = int.from_bytes(raw[offset:offset + 4], "little")
            if option == 0:
                return None
            if option == 1:
                return b58encode(raw[offset + 4:offset + 36])
            return "unknown"

        return {
            "ok": True,
            "owner_program": result.get("owner"),
            "mint_authority": read_authority(0),
            "supply_raw": int.from_bytes(raw[36:44], "little"),
            "decimals": raw[44],
            "initialized": raw[45] == 1,
            "freeze_authority": read_authority(46),
            "token_program": "Token-2022" if result.get("owner") == TOKEN_2022_PROGRAM else "SPL Token",
            "extensions": (
                fetch_token2022_extensions(mint)
                if result.get("owner") == TOKEN_2022_PROGRAM else []
            ),
        }

    except Exception as error:
        return {"ok": False, "error": str(error)}



def verify_pool_membership(mint, pools):
    key = get_api_key()
    if not key:
        return pools

    verified = []

    for pool in pools:
        item = dict(pool)
        pool_address = item.get("address")

        if item.get("token_match") is not None:
            verified.append(item)
            continue

        if not pool_address:
            item["token_match"] = None
            verified.append(item)
            continue

        try:
            response = requests.get(
                f"{BASE_URL}/onchain/networks/solana/pools/{pool_address}",
                headers={"x-cg-pro-api-key": key},
                params={"include": "base_token,quote_token"},
                timeout=20
            )
            response.raise_for_status()
            payload = response.json()

            relationships = payload.get("data", {}).get("relationships", {})
            token_ids = set()

            for side in ("base_token", "quote_token"):
                relation = relationships.get(side, {}).get("data")
                if relation and relation.get("id"):
                    token_ids.add(relation["id"].split("_")[-1])

            included = payload.get("included", [])
            for token in included:
                if token.get("type") == "token":
                    address = token.get("attributes", {}).get("address")
                    if address:
                        token_ids.add(address)

            item["token_match"] = True if mint in token_ids else (
                False if len(token_ids) >= 2 else None
            )

        except Exception:
            item["token_match"] = None

        verified.append(item)

    return verified


def fetch_new_pools(limit=20, kind="new_pools"):
    """Newest (or, with kind="trending_pools", trending) Solana pools.

    Returns [{name, pool_address, token (base token mint), created_at, reserve_usd}].
    """
    key = get_api_key()
    if not key:
        return []
    try:
        response = requests.get(
            f"{ONCHAIN_BASE}/{kind}",
            headers={"x-cg-pro-api-key": key},
            params={"include": "base_token"},
            timeout=20,
        )
        if response.status_code != 200:
            return []
        pools = []
        for item in response.json().get("data", [])[:limit]:
            attributes = item.get("attributes", {})
            base = (item.get("relationships", {}).get("base_token", {}).get("data") or {}).get("id", "")
            pools.append({
                "name": attributes.get("name"),
                "pool_address": attributes.get("address"),
                "token": base.split("_", 1)[-1] if base else None,
                "created_at": attributes.get("pool_created_at"),
                "reserve_usd": attributes.get("reserve_in_usd"),
            })
        return [pool for pool in pools if pool["token"]]
    except (requests.RequestException, ValueError):
        return []


def fetch_price_history(pool_address, mint, days=31):
    """Daily closes for the token in one pool, oldest first.

    Uses CoinGecko's pool OHLCV with token=<mint>, so the price is the
    token's even when it is the quote side of the pool. Returns
    {"ok": True, "pool": address, "closes": [(unix_ts, close), ...]} or
    {"ok": False, "error": ...}.
    """
    key = get_api_key()
    if not key or not pool_address:
        return {"ok": False, "error": "No API key or pool for price history."}
    try:
        response = requests.get(
            f"{ONCHAIN_BASE}/pools/{pool_address}/ohlcv/day",
            headers={"x-cg-pro-api-key": key},
            params={"limit": days, "currency": "usd", "token": mint},
            timeout=20,
        )
        if response.status_code != 200:
            return {"ok": False, "error": f"CoinGecko API returned HTTP {response.status_code}"}
        rows = (response.json().get("data") or {}).get("attributes", {}).get("ohlcv_list") or []
        closes = sorted((int(row[0]), float(row[4])) for row in rows if len(row) >= 5 and row[4])
        if not closes:
            return {"ok": False, "error": "No price history for this pool yet."}
        return {"ok": True, "pool": pool_address, "closes": closes}
    except (requests.RequestException, ValueError, TypeError) as error:
        return {"ok": False, "error": str(error)}
