"""Shared JSON API routing for Solana Exit Radar.

Both entry points use this module so behaviour is identical everywhere:

- ``server.py`` — local / Procfile hosts (``http.server``).
- ``api/index.py`` — Vercel Python serverless function.

The CoinGecko API key is read from the environment inside
``radar.coingecko``; it never reaches the browser and is never printed.
"""

from __future__ import annotations

import os

from . import analyze, coingecko


def handle_api(path: str, params: dict) -> tuple[int, dict]:
    """Route one ``/api/*`` GET request. Returns ``(status, payload)``."""
    if path == "/api/health":
        return 200, {
            "status": "ok",
            "live_mode_available": coingecko.has_api_key(),
            "api_tier": os.environ.get("COINGECKO_API_TIER", "pro"),
        }

    if path == "/api/analyze":
        try:
            result = analyze.analyze_live(
                params.get("address", ""), params.get("size_usd", "")
            )
        except ValueError as exc:
            return 400, {"error": str(exc)}
        except coingecko.CoinGeckoError as exc:
            return exc.status, {"error": exc.message}
        return 200, result

    if path == "/api/demo":
        try:
            result = analyze.analyze_demo(
                params.get("scenario", "liquid"), params.get("size_usd", "1000")
            )
        except ValueError as exc:
            return 400, {"error": str(exc)}
        return 200, result

    return 404, {"error": "Not found"}
