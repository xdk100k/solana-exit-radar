"""Constant-product (x*y=k) price-impact estimation for a token exit.

Model and assumptions (also shown in the UI so judges can audit the numbers):

* A pool's ``reserve_in_usd`` (from CoinGecko) is the USD value of BOTH sides
  of the pool. We assume the pool is balanced at spot price, so the quote
  side (the side you receive when selling, e.g. SOL/USDC) is worth about
  ``reserve_in_usd / 2``. Call that Q.
* You sell tokens whose spot value is S USD. In a constant-product pool the
  quote you actually receive is  Q * S / (Q + S).  So the execution
  shortfall versus spot ("price impact") is  S / (Q + S).
* Splitting a sell across several pools that share the same spot price gives
  the same result as one pool whose Q is the sum of the pools' Q values
  (when split in proportion to depth), so the combined estimate uses
  Q_total = sum(reserve_in_usd) / 2 over the top pools.
* Real Solana pools (Raydium, Orca, Meteora, PumpSwap...) may use
  concentrated liquidity, dynamic fees, or bonding curves, so this is an
  estimate, not a quote. An assumed pool fee (default 0.25%) is applied on
  top and reported separately so the two costs are never conflated.
"""

from __future__ import annotations

DEFAULT_FEE_PCT = 0.25


def quote_side_usd(reserve_in_usd: float) -> float:
    """Estimated USD value of the quote side of a balanced pool."""
    if reserve_in_usd is None or reserve_in_usd <= 0:
        return 0.0
    return reserve_in_usd / 2.0


def impact_for_sell(sell_usd: float, quote_reserve_usd: float) -> dict:
    """Price impact of selling ``sell_usd`` (spot value) into a CPMM pool.

    Returns dict with received_usd (before pool fee), impact_pct
    (execution shortfall vs spot, in percent), and the marginal price
    change after the trade in percent.
    """
    if sell_usd <= 0:
        raise ValueError("sell_usd must be positive")
    if quote_reserve_usd <= 0:
        return {
            "received_usd": 0.0,
            "impact_pct": 100.0,
            "marginal_price_change_pct": -100.0,
        }
    received = quote_reserve_usd * sell_usd / (quote_reserve_usd + sell_usd)
    impact_pct = 100.0 * sell_usd / (quote_reserve_usd + sell_usd)
    # Marginal price scales by 1 / (1 + S/Q)^2 after the trade.
    ratio = 1.0 + sell_usd / quote_reserve_usd
    marginal_change_pct = 100.0 * (1.0 / (ratio * ratio) - 1.0)
    return {
        "received_usd": received,
        "impact_pct": impact_pct,
        "marginal_price_change_pct": marginal_change_pct,
    }


def max_sell_for_impact(target_impact_pct: float, quote_reserve_usd: float) -> float:
    """Largest spot-value sell (USD) keeping impact at or below the target.

    Inverts impact = S / (Q + S):  S = impact * Q / (1 - impact).
    """
    if not 0 < target_impact_pct < 100:
        raise ValueError("target_impact_pct must be between 0 and 100")
    if quote_reserve_usd <= 0:
        return 0.0
    impact = target_impact_pct / 100.0
    return impact * quote_reserve_usd / (1.0 - impact)


def estimate_exit(
    sell_usd: float,
    pools: list[dict],
    fee_pct: float = DEFAULT_FEE_PCT,
) -> dict:
    """Full exit estimate across the token's top pools.

    ``pools`` items need at least ``reserve_in_usd``; ``name``/``dex`` are
    passed through for display. Returns per-pool impact (if the whole sell
    hit that single pool), the combined split-across-pools estimate, fee
    estimate, net received, and max sell sizes for 2% / 5% impact.
    """
    if sell_usd <= 0:
        raise ValueError("sell_usd must be positive")

    per_pool = []
    total_reserve = 0.0
    for pool in pools:
        reserve = pool.get("reserve_in_usd") or 0.0
        total_reserve += reserve
        q = quote_side_usd(reserve)
        result = impact_for_sell(sell_usd, q)
        per_pool.append(
            {
                "name": pool.get("name"),
                "dex": pool.get("dex"),
                "address": pool.get("address"),
                "reserve_in_usd": reserve,
                "quote_side_usd": q,
                "impact_pct_if_solo": result["impact_pct"],
                "received_usd_if_solo": result["received_usd"],
            }
        )

    q_total = quote_side_usd(total_reserve)
    combined = impact_for_sell(sell_usd, q_total)
    fee_usd = combined["received_usd"] * fee_pct / 100.0
    net_received = combined["received_usd"] - fee_usd
    total_cost_pct = 100.0 * (1.0 - net_received / sell_usd) if sell_usd else 100.0

    return {
        "sell_usd": sell_usd,
        "total_reserve_in_usd": total_reserve,
        "combined_quote_side_usd": q_total,
        "impact_pct": combined["impact_pct"],
        "marginal_price_change_pct": combined["marginal_price_change_pct"],
        "gross_received_usd": combined["received_usd"],
        "assumed_fee_pct": fee_pct,
        "assumed_fee_usd": fee_usd,
        "net_received_usd": net_received,
        "total_cost_pct": total_cost_pct,
        "max_sell_2pct_usd": max_sell_for_impact(2.0, q_total),
        "max_sell_5pct_usd": max_sell_for_impact(5.0, q_total),
        "per_pool": per_pool,
        "assumptions": [
            "Constant-product (x*y=k) model; quote side of each pool estimated "
            "as reserve_in_usd / 2 (balanced pool at spot).",
            "Combined figure assumes the sell is split across the top pools "
            "in proportion to their depth and all pools share one spot price.",
            f"Pool fee assumed at {fee_pct}% of proceeds; shown separately "
            "from price impact.",
            "Concentrated-liquidity pools (Orca Whirlpools, Raydium CLMM, "
            "Meteora DLMM) can differ materially from this estimate, in "
            "either direction. This is an estimate, not a swap quote.",
        ],
    }
