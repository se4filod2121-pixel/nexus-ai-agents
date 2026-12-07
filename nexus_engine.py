import base64
import os
import re
import time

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
        return {"ok": False, "error": safe_error(error)}


ONCHAIN_BASE = f"{BASE_URL}/onchain/networks/solana"
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"


_SECRET_QUERY = re.compile(r"((?:api[-_]?key|key|token|secret)=)[^&\s'\"]+", re.IGNORECASE)


def safe_error(error):
    """Error text that is safe to show: hides the RPC address and any key in a URL.

    requests puts the full URL in its messages ("429 ... for url: https://...?api-key=..."),
    and SOLANA_RPC_URL usually carries a provider key.
    """
    text = str(error)
    private_rpc = os.getenv("SOLANA_RPC_URL", "").strip()
    if private_rpc:
        text = text.replace(private_rpc, "<Solana RPC>")
    return _SECRET_QUERY.sub(r"\1***", text)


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
        return {"ok": False, "error": safe_error(error)}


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
        return {"ok": False, "error": safe_error(error)}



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
        return {"ok": False, "error": safe_error(error)}


JUPITER_QUOTE_URL = os.getenv("JUPITER_QUOTE_URL", "https://lite-api.jup.ag/swap/v1/quote")
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDT_MINT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"


def fetch_exit_quotes(mint, decimals, price_usd, sizes_usd=(100, 1_000, 10_000)):
    """Ask Jupiter what selling the token for a stablecoin (USDC; USDT for
    USDC itself; both have 6 decimals) would return.

    For each USD size, the token amount is size / CoinGecko price. Returns
    {"ok": True, "quotes": [{"size_usd", "received_usd", "loss_pct",
    "price_impact_pct", "route", "error"}]} or {"ok": False, "error": ...}.
    A quote with "error" means Jupiter found no way to sell that amount.
    """
    output_mint = USDT_MINT if mint == USDC_MINT else USDC_MINT
    try:
        decimals = int(decimals)
        price_usd = float(price_usd)
    except (TypeError, ValueError):
        return {"ok": False, "error": "Price or decimals unknown, so the sell size cannot be set."}
    if price_usd <= 0:
        return {"ok": False, "error": "Price unknown, so the sell size cannot be set."}

    quotes = []
    for size in sizes_usd:
        amount = int(size / price_usd * 10 ** decimals)
        quote = {"size_usd": size, "received_usd": None, "loss_pct": None,
                 "price_impact_pct": None, "route": None, "error": None}
        for attempt in range(3):
            try:
                response = requests.get(
                    JUPITER_QUOTE_URL,
                    params={"inputMint": mint, "outputMint": output_mint, "amount": amount,
                            "slippageBps": 500, "restrictIntermediateTokens": "true"},
                    timeout=15,
                )
            except requests.RequestException as error:
                quote["error"] = f"Jupiter could not be reached ({type(error).__name__})."
                break
            if response.status_code == 429 and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            try:
                payload = response.json()
            except ValueError:
                payload = {}
            if response.status_code == 200 and payload.get("outAmount"):
                received = int(payload["outAmount"]) / 1e6
                quote.update(
                    received_usd=received,
                    loss_pct=(1 - received / size) * 100,
                    price_impact_pct=float(payload.get("priceImpactPct") or 0) * 100,
                    route=" → ".join(
                        step.get("swapInfo", {}).get("label", "?") for step in payload.get("routePlan", [])
                    ),
                )
            else:
                quote["error"] = payload.get("error") or f"Jupiter returned HTTP {response.status_code}."
            break
        quotes.append(quote)
        if quote["error"] and "reached" in quote["error"]:
            return {"ok": False, "error": quote["error"]}
    return {"ok": True, "quotes": quotes, "output": "USDT" if output_mint == USDT_MINT else "USDC"}


TOKEN_PROGRAMS = ("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", TOKEN_2022_PROGRAM)


def fetch_wallet_tokens(owner):
    """Token balances of a wallet, read from the chain (SPL Token and Token-2022).

    Returns {"ok": True, "tokens": {mint: amount}} with zero balances left
    out, or {"ok": False, "error": ...}.
    """
    tokens = {}
    try:
        for program in TOKEN_PROGRAMS:
            result = _rpc("getTokenAccountsByOwner",
                          [owner, {"programId": program}, {"encoding": "jsonParsed", "commitment": "confirmed"}])
            for account in (result or {}).get("value", []):
                info = account.get("account", {}).get("data", {}).get("parsed", {}).get("info", {})
                amount = (info.get("tokenAmount") or {}).get("uiAmount") or 0
                if info.get("mint") and amount > 0:
                    tokens[info["mint"]] = tokens.get(info["mint"], 0) + amount
    except (requests.RequestException, ValueError, TypeError) as error:
        return {"ok": False, "error": safe_error(error) or "Solana RPC could not be read."}
    return {"ok": True, "tokens": tokens}


def fetch_token_prices(mints):
    """CoinGecko onchain USD prices for many Solana tokens: {mint: price}.

    Tokens CoinGecko has no price for are left out.
    """
    key = get_api_key()
    prices = {}
    if not key:
        return prices
    mints = list(mints)
    for start in range(0, len(mints), 100):
        batch = ",".join(mints[start:start + 100])
        try:
            response = requests.get(
                f"{BASE_URL}/onchain/simple/networks/solana/token_price/{batch}",
                headers={"x-cg-pro-api-key": key}, timeout=20,
            )
            if response.status_code != 200:
                continue
            found = (response.json().get("data") or {}).get("attributes", {}).get("token_prices") or {}
            prices.update({mint: float(price) for mint, price in found.items() if price is not None})
        except (requests.RequestException, ValueError, TypeError):
            continue
    return prices


def fetch_token_state(mint):
    """Price, total reserve and decimals now, in one CoinGecko call (for follow-ups).

    {"ok": True, "price_usd", "reserve_usd", "decimals"}, or {"ok": False, "listed": False}
    when CoinGecko no longer knows the token, or {"ok": False, "error"} on other failures.
    """
    key = get_api_key()
    if not key:
        return {"ok": False, "error": "CoinGecko API key is not set (COINGECKO_API_KEY)."}
    try:
        response = requests.get(f"{ONCHAIN_BASE}/tokens/{mint}", headers={"x-cg-pro-api-key": key}, timeout=20)
        if response.status_code == 404:
            return {"ok": False, "listed": False}
        if response.status_code != 200:
            return {"ok": False, "error": f"CoinGecko API returned HTTP {response.status_code}"}
        token = (response.json().get("data") or {}).get("attributes") or {}

        def number(value):
            try:
                return float(value) if value is not None else None
            except (TypeError, ValueError):
                return None

        return {"ok": True, "price_usd": number(token.get("price_usd")),
                "reserve_usd": number(token.get("total_reserve_in_usd")), "decimals": token.get("decimals")}
    except (requests.RequestException, ValueError) as error:
        return {"ok": False, "error": safe_error(error)}
