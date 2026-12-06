import os
import requests
import streamlit as st

BASE_URL = "https://pro-api.coingecko.com/api/v3"

def get_api_key():
    key = os.getenv("COINGECKO_API_KEY", "").strip()
    if not key:
        try:
            key = st.secrets.get("COINGECKO_API_KEY", "")
        except Exception:
            pass
    return key.strip() if key else None

def fetch_token_data(mint):
    key = get_api_key()

    if not key:
        return {
            "ok": False,
            "error": "CoinGecko API anahtarı henüz ayarlanmamış."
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
                "error": f"CoinGecko API yanıtı: HTTP {response.status_code}"
            }

        payload = response.json()
        token = payload.get("data", {}).get("attributes", {})

        included = payload.get("included", [])
        pools = [
            item.get("attributes", {})
            for item in included
            if item.get("type") == "pool"
        ]

        return {
            "ok": True,
            "token": token,
            "pools": pools
        }

    except requests.RequestException as error:
        return {"ok": False, "error": str(error)}


def fetch_solana_mint_info(mint):
    rpc_url = "https://api.mainnet-beta.solana.com"

    try:
        response = requests.post(
            rpc_url,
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
            return {"ok": False, "error": "Mint hesabı bulunamadı."}

        import base64
        raw = base64.b64decode(result["data"][0])

        if len(raw) < 82:
            return {"ok": False, "error": "Mint verisi okunamadı."}

        def read_authority(offset):
            option = int.from_bytes(raw[offset:offset + 4], "little")
            if option == 0:
                return None
            if option == 1:
                import base58
                return base58.b58encode(raw[offset + 4:offset + 36]).decode()
            return "Bilinmeyen"

        return {
            "ok": True,
            "owner_program": result.get("owner"),
            "mint_authority": read_authority(0),
            "supply_raw": int.from_bytes(raw[36:44], "little"),
            "decimals": raw[44],
            "initialized": raw[45] == 1,
            "freeze_authority": read_authority(46)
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

        if not pool_address:
            item["token_match"] = None
            verified.append(item)
            continue

        try:
            response = requests.get(
                f"{BASE_URL}/onchain/networks/solana/pools/{pool_address}",
                headers={"x-cg-pro-api-key": key},
                params={
                    "include": "base_token,quote_token",
                    "include_composition": "true"
                },
                timeout=20
            )
            response.raise_for_status()
            payload = response.json()

            pool_data = payload.get("data", {})
            attributes = pool_data.get("attributes", {})

            for field in (
                "reserve_in_usd",
                "base_token_liquidity_usd",
                "quote_token_liquidity_usd",
                "base_token_balance",
                "quote_token_balance"
            ):
                item[field] = attributes.get(field)

            relationships = pool_data.get("relationships", {})
            token_ids = set()

            for side in ("base_token", "quote_token"):
                relation = relationships.get(side, {}).get("data")
                if relation and relation.get("id"):
                    token_ids.add(relation["id"].split("_")[-1])

            for token in payload.get("included", []):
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

def verify_pool_membership(mint, pools):
    key = get_api_key()
    if not key:
        return pools

    verified = []

    for pool in pools:
        item = dict(pool)
        pool_address = item.get("address")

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
