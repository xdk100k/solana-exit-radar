"""Clearly labelled SAMPLE data for demo mode (no API key required).

Everything in this module is invented for demonstration. Token names carry
"(SAMPLE)", addresses are not real mints, and the API response is flagged
``data_source: "demo"`` so the UI shows a permanent sample-data banner.
Sample numbers are never presented as live market data.
"""

from __future__ import annotations

import math

# Deterministic pseudo-random walk so the demo chart looks the same for
# every visitor and in screenshots.
def _sample_ohlcv(start_price: float, drift: float, volatility: float, days: int = 30):
    candles = []
    price = start_price
    base_ts = 1_764_000_000  # fixed timestamp; sample data, not "today"
    for i in range(days):
        wave = math.sin(i * 1.7) * volatility + math.cos(i * 0.6) * volatility * 0.5
        open_ = price
        close = price * (1 + drift + wave)
        high = max(open_, close) * (1 + volatility * 0.6)
        low = min(open_, close) * (1 - volatility * 0.6)
        volume = 50_000 * (1 + abs(wave) * 8) * (start_price / 0.01) ** 0.1
        candles.append(
            [base_ts + i * 86_400, open_, high, low, close, round(volume, 2)]
        )
        price = close
    return candles


SCENARIOS = {
    "liquid": {
        "label": "Sample: deep liquidity, authorities revoked",
        "token": {
            "address": "SAMPLEliquid1111111111111111111111111111111",
            "name": "Sample Liquid Token (SAMPLE)",
            "symbol": "SAMPLE-LIQ",
            "price_usd": 0.8421,
            "fdv_usd": 84_210_000,
            "market_cap_usd": 61_400_000,
            "total_reserve_in_usd": 2_450_000,
            "volume_24h_usd": 1_180_000,
        },
        "pools": [
            {
                "name": "SAMPLE-LIQ / SOL",
                "dex": "raydium",
                "address": "SAMPLEpoolLiquid11111111111111111111111111",
                "reserve_in_usd": 1_720_000,
                "volume_24h_usd": 860_000,
                "pool_created_at": "2025-03-14T00:00:00Z",
            },
            {
                "name": "SAMPLE-LIQ / USDC",
                "dex": "orca",
                "address": "SAMPLEpoolLiquid22222222222222222222222222",
                "reserve_in_usd": 730_000,
                "volume_24h_usd": 320_000,
                "pool_created_at": "2025-05-02T00:00:00Z",
            },
        ],
        "info": {
            "mint_authority": "no",
            "freeze_authority": "no",
            "is_honeypot": False,
            "holder_count": 48_210,
            "top10_holder_pct": 21.4,
            "developer_holding_pct": 0.8,
            "gt_score": 82.0,
        },
        "ohlcv": _sample_ohlcv(0.71, 0.006, 0.018),
    },
    "thin": {
        "label": "Sample: thin liquidity, mint authority active",
        "token": {
            "address": "SAMPLEthin111111111111111111111111111111111",
            "name": "Sample Thin Token (SAMPLE)",
            "symbol": "SAMPLE-THIN",
            "price_usd": 0.00317,
            "fdv_usd": 3_170_000,
            "market_cap_usd": 2_540_000,
            "total_reserve_in_usd": 38_500,
            "volume_24h_usd": 9_400,
        },
        "pools": [
            {
                "name": "SAMPLE-THIN / SOL",
                "dex": "pumpswap",
                "address": "SAMPLEpoolThin1111111111111111111111111111",
                "reserve_in_usd": 38_500,
                "volume_24h_usd": 9_400,
                "pool_created_at": "2025-11-28T00:00:00Z",
            },
        ],
        "info": {
            "mint_authority": "yes",
            "freeze_authority": "no",
            "is_honeypot": "unknown",
            "holder_count": 1_240,
            "top10_holder_pct": 44.9,
            "developer_holding_pct": 6.2,
            "gt_score": 47.0,
        },
        "ohlcv": _sample_ohlcv(0.0042, -0.011, 0.045),
    },
    "risky": {
        "label": "Sample: freeze authority active, concentrated holders",
        "token": {
            "address": "SAMPLErisky11111111111111111111111111111111",
            "name": "Sample Risky Token (SAMPLE)",
            "symbol": "SAMPLE-RISK",
            "price_usd": 0.000412,
            "fdv_usd": 412_000,
            "market_cap_usd": 388_000,
            "total_reserve_in_usd": 6_800,
            "volume_24h_usd": 1_150,
        },
        "pools": [
            {
                "name": "SAMPLE-RISK / SOL",
                "dex": "raydium",
                "address": "SAMPLEpoolRisky111111111111111111111111111",
                "reserve_in_usd": 6_800,
                "volume_24h_usd": 1_150,
                "pool_created_at": "2025-12-10T00:00:00Z",
            },
        ],
        "info": {
            "mint_authority": "yes",
            "freeze_authority": "yes",
            "is_honeypot": "unknown",
            "holder_count": 86,
            "top10_holder_pct": 78.3,
            "developer_holding_pct": 18.5,
            "gt_score": 18.0,
        },
        "ohlcv": _sample_ohlcv(0.0009, -0.028, 0.07),
    },
}
