"""Orchestration: fetch (live or demo) -> normalize -> impact -> decision."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from . import coingecko, demo
from .decision import decide
from .impact import estimate_exit

# Solana mint addresses are base58 (no 0, O, I, l), typically 32-44 chars.
_ADDRESS_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def validate_address(address: str) -> str:
    address = (address or "").strip()
    if not _ADDRESS_RE.match(address):
        raise ValueError(
            "That does not look like a Solana mint address "
            "(base58, 32-44 characters, no 0/O/I/l)."
        )
    return address


def validate_size(size_usd) -> float:
    try:
        size = float(size_usd)
    except (TypeError, ValueError):
        raise ValueError("Position size must be a number in USD.")
    if size <= 0:
        raise ValueError("Position size must be greater than $0.")
    if size > 10_000_000:
        raise ValueError("Position size is capped at $10,000,000 for this tool.")
    return size


def _to_float(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _to_int(value):
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _normalize_authority(value):
    """Live API returns "yes"/"no" strings; tolerate booleans too."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, str) and value.strip().lower() in ("yes", "no"):
        return value.strip().lower()
    return None


def _normalize_honeypot(value):
    """Live API returns "yes"/"no"/"unknown" strings (verified 12 Dec 2026:
    BONK -> "unknown"). Map to True/False/"unknown" so the decision rule
    that checks `is True` cannot miss a "yes"."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        v = value.strip().lower()
        if v == "yes":
            return True
        if v == "no":
            return False
        if v == "unknown":
            return "unknown"
    return None


def _pool_age_days(created_at: str | None):
    if not created_at:
        return None
    try:
        created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (datetime.now(timezone.utc) - created).total_seconds() / 86_400


def _normalize_live(token_payload: dict, info_payload: dict, ohlcv_payload: dict):
    """Map CoinGecko onchain payloads to the internal shape used by demo.py."""
    attrs = (token_payload.get("data") or {}).get("attributes") or {}
    volume = attrs.get("volume_usd") or {}
    token = {
        "address": attrs.get("address"),
        "name": attrs.get("name"),
        "symbol": attrs.get("symbol"),
        "price_usd": _to_float(attrs.get("price_usd")),
        "fdv_usd": _to_float(attrs.get("fdv_usd")),
        "market_cap_usd": _to_float(attrs.get("market_cap_usd")),
        "total_reserve_in_usd": _to_float(attrs.get("total_reserve_in_usd")),
        "volume_24h_usd": _to_float(volume.get("h24")),
    }

    pools = []
    for item in token_payload.get("included") or []:
        if item.get("type") != "pool":
            continue
        p = item.get("attributes") or {}
        rel = item.get("relationships") or {}
        dex = ((rel.get("dex") or {}).get("data") or {}).get("id")
        p_volume = p.get("volume_usd") or {}
        pools.append(
            {
                "name": p.get("name"),
                "dex": dex,
                "address": p.get("address"),
                "reserve_in_usd": _to_float(p.get("reserve_in_usd")) or 0.0,
                "volume_24h_usd": _to_float(p_volume.get("h24")),
                "pool_created_at": p.get("pool_created_at"),
            }
        )
    pools.sort(key=lambda p: p["reserve_in_usd"], reverse=True)

    info_attrs = (info_payload.get("data") or {}).get("attributes") or {}
    holders = info_attrs.get("holders") or {}
    distribution = holders.get("distribution_percentage") or {}
    info = {
        "mint_authority": _normalize_authority(info_attrs.get("mint_authority")),
        "freeze_authority": _normalize_authority(
            info_attrs.get("freeze_authority")
        ),
        "is_honeypot": _normalize_honeypot(info_attrs.get("is_honeypot")),
        "holder_count": _to_int(holders.get("count")),
        "top10_holder_pct": _to_float(distribution.get("top_10")),
        "developer_holding_pct": _to_float(
            info_attrs.get("developer_holding_percentage")
        ),
        "gt_score": _to_float(info_attrs.get("gt_score")),
    }

    ohlcv_attrs = (ohlcv_payload.get("data") or {}).get("attributes") or {}
    ohlcv = ohlcv_attrs.get("ohlcv_list") or []
    # API returns newest first; chart wants oldest first.
    ohlcv = sorted(ohlcv, key=lambda c: c[0])

    return token, pools, info, ohlcv


def _build_result(data_source, token, pools, info, ohlcv, size_usd, endpoints):
    exit_estimate = estimate_exit(size_usd, pools)
    ages = [a for a in (_pool_age_days(p.get("pool_created_at")) for p in pools)
            if a is not None]
    metrics = {
        "impact_pct": exit_estimate["impact_pct"] if pools else None,
        "total_reserve_in_usd": exit_estimate["total_reserve_in_usd"] or None,
        "volume_24h_usd": token.get("volume_24h_usd"),
        "sell_usd": size_usd,
        "mint_authority": info.get("mint_authority"),
        "freeze_authority": info.get("freeze_authority"),
        "is_honeypot": info.get("is_honeypot"),
        "top10_holder_pct": info.get("top10_holder_pct"),
        "holder_count": info.get("holder_count"),
        "developer_holding_pct": info.get("developer_holding_pct"),
        "gt_score": info.get("gt_score"),
        "pool_count": len(pools),
        "oldest_pool_age_days": max(ages) if ages else None,
    }
    return {
        "data_source": data_source,  # "live" or "demo"
        "token": token,
        "pools": pools,
        "info": info,
        "ohlcv": ohlcv,
        "exit": exit_estimate,
        "decision": decide(metrics),
        "endpoints_used": endpoints,
    }


def analyze_live(address: str, size_usd: float) -> dict:
    address = validate_address(address)
    size_usd = validate_size(size_usd)
    token_payload = coingecko.fetch_token(address)
    # Info/OHLCV failures should not kill the whole analysis: missing
    # security data is reported as "not reported", never as safe.
    try:
        info_payload = coingecko.fetch_token_info(address)
    except coingecko.CoinGeckoError:
        info_payload = {}
    try:
        ohlcv_payload = coingecko.fetch_ohlcv(address)
    except coingecko.CoinGeckoError:
        ohlcv_payload = {}
    token, pools, info, ohlcv = _normalize_live(
        token_payload, info_payload, ohlcv_payload
    )
    endpoints = [
        f"GET /onchain/networks/solana/tokens/{address}?include=top_pools",
        f"GET /onchain/networks/solana/tokens/{address}/info",
        f"GET /onchain/networks/solana/tokens/{address}/ohlcv/day?aggregate=1&limit=30",
    ]
    return _build_result("live", token, pools, info, ohlcv, size_usd, endpoints)


def analyze_demo(scenario: str, size_usd: float) -> dict:
    size_usd = validate_size(size_usd)
    data = demo.SCENARIOS.get(scenario)
    if data is None:
        raise ValueError(
            f"Unknown demo scenario '{scenario}'. "
            f"Choose one of: {', '.join(demo.SCENARIOS)}."
        )
    return _build_result(
        "demo",
        dict(data["token"]),
        [dict(p) for p in data["pools"]],
        dict(data["info"]),
        list(data["ohlcv"]),
        size_usd,
        ["demo sample data (no API call made)"],
    )
