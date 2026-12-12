"""CoinGecko onchain (GeckoTerminal) API client — server-side only.

The API key is read from the COINGECKO_API_KEY environment variable and is
only ever sent in the request header from this backend. It is never exposed
to the browser.

Plans:
* Analyst and above (default): base https://pro-api.coingecko.com/api/v3,
  header ``x-cg-pro-api-key``.
* Demo key: set COINGECKO_API_TIER=demo, base https://api.coingecko.com/api/v3,
  header ``x-cg-demo-api-key``. (Onchain endpoints are available on demo
  keys with tighter rate limits; some fields may be missing.)
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

NETWORK = "solana"
TIMEOUT_SECONDS = 20


class CoinGeckoError(Exception):
    """User-facing API error with an HTTP status to return to the browser."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.message = message
        self.status = status


def api_config() -> tuple[str | None, str, str]:
    """Return (api_key, base_url, header_name) from the environment."""
    key = os.environ.get("COINGECKO_API_KEY", "").strip() or None
    tier = os.environ.get("COINGECKO_API_TIER", "pro").strip().lower()
    if tier == "demo":
        return key, "https://api.coingecko.com/api/v3", "x-cg-demo-api-key"
    return key, "https://pro-api.coingecko.com/api/v3", "x-cg-pro-api-key"


def has_api_key() -> bool:
    return api_config()[0] is not None


def _get(path: str, params: dict | None = None) -> dict:
    key, base, header = api_config()
    if not key:
        raise CoinGeckoError(
            "No COINGECKO_API_KEY is configured on the server. "
            "Use the clearly labelled demo scenarios, or set the key and restart.",
            status=503,
        )
    url = base + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={header: key, "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:500]
        if exc.code in (401, 403):
            raise CoinGeckoError(
                "CoinGecko rejected the API key (HTTP "
                f"{exc.code}). Check COINGECKO_API_KEY and that "
                "COINGECKO_API_TIER matches the key type (pro vs demo).",
                status=502,
            ) from exc
        if exc.code == 404:
            raise CoinGeckoError(
                "Token not found on Solana in CoinGecko onchain data. "
                "Check the mint address — the token may be too new, "
                "unlisted, or on another network.",
                status=404,
            ) from exc
        if exc.code == 429:
            raise CoinGeckoError(
                "CoinGecko rate limit hit (HTTP 429). Wait a minute and retry.",
                status=429,
            ) from exc
        raise CoinGeckoError(
            f"CoinGecko API error (HTTP {exc.code}): {body}", status=502
        ) from exc
    except urllib.error.URLError as exc:
        raise CoinGeckoError(
            f"Could not reach CoinGecko API: {exc.reason}", status=502
        ) from exc


def fetch_token(address: str) -> dict:
    """Token market data + top pools (one call).

    GET /onchain/networks/solana/tokens/{address}?include=top_pools
    """
    return _get(
        f"/onchain/networks/{NETWORK}/tokens/{urllib.parse.quote(address)}",
        {"include": "top_pools"},
    )


def fetch_token_info(address: str) -> dict:
    """Token security/holder info.

    GET /onchain/networks/solana/tokens/{address}/info
    (mint/freeze authority, honeypot flag, holder distribution, GT Score)
    """
    return _get(
        f"/onchain/networks/{NETWORK}/tokens/{urllib.parse.quote(address)}/info"
    )


def fetch_ohlcv(address: str, timeframe: str = "day", limit: int = 30) -> dict:
    """OHLCV candles from the token's most liquid pool.

    GET /onchain/networks/solana/tokens/{address}/ohlcv/{timeframe}
    """
    return _get(
        f"/onchain/networks/{NETWORK}/tokens/{urllib.parse.quote(address)}"
        f"/ohlcv/{timeframe}",
        {"aggregate": 1, "limit": limit},
    )
