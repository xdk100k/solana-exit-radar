"""Transparent Buy / Watch / Avoid decision rules.

Every rule that fires produces a human-readable reason with the metric value
that triggered it, so the verdict can be audited. Severity levels:

* ``avoid``  - any single one forces the verdict to Avoid.
* ``watch``  - any single one caps the verdict at Watch.
* ``good``   - positive evidence, shown so the user sees both sides.
* ``info``   - context that does not change the verdict.

"Buy" here means: at the position size entered, the exit looks feasible and
no major red flags were found in the CoinGecko data. It is NOT a prediction
that the price will rise, and it is not financial advice.
"""

from __future__ import annotations


def _fmt_usd(value: float) -> str:
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.1f}K"
    return f"${value:.0f}"


def decide(metrics: dict) -> dict:
    """Apply the rules to a metrics dict and return verdict + reasons.

    Expected metrics keys (any may be None when the API does not provide
    them; missing data is reported as info, never silently treated as safe):
      impact_pct, total_reserve_in_usd, volume_24h_usd, sell_usd,
      mint_authority ("yes"/"no"/None), freeze_authority, is_honeypot
      (True/False/"unknown"/None), top10_holder_pct, holder_count,
      developer_holding_pct, gt_score, pool_count, oldest_pool_age_days
    """
    reasons: list[dict] = []

    def add(severity: str, text: str) -> None:
        reasons.append({"severity": severity, "text": text})

    impact = metrics.get("impact_pct")
    liquidity = metrics.get("total_reserve_in_usd")
    volume = metrics.get("volume_24h_usd")
    sell = metrics.get("sell_usd") or 0.0

    # --- Exit feasibility at the requested size -------------------------
    if impact is None:
        add("watch", "Price impact could not be estimated (no pool liquidity data).")
    elif impact > 15:
        add(
            "avoid",
            f"Selling {_fmt_usd(sell)} would move the price about "
            f"{impact:.1f}% against you — the exit is effectively blocked "
            "at this size.",
        )
    elif impact > 5:
        add(
            "watch",
            f"Estimated price impact is {impact:.1f}% for a "
            f"{_fmt_usd(sell)} exit — you would give up a noticeable "
            "slice to slippage.",
        )
    elif impact > 2:
        add(
            "info",
            f"Estimated price impact is {impact:.1f}% for a "
            f"{_fmt_usd(sell)} exit — noticeable but manageable.",
        )
    else:
        add(
            "good",
            f"Estimated price impact is only {impact:.2f}% for a "
            f"{_fmt_usd(sell)} exit — liquidity can absorb this size.",
        )

    # --- Absolute liquidity depth ---------------------------------------
    if liquidity is None:
        add("info", "Total pool liquidity was not reported by the API.")
    elif liquidity < 10_000:
        add(
            "avoid",
            f"Total liquidity across top pools is only {_fmt_usd(liquidity)} "
            "— a single modest sell can drain the pool.",
        )
    elif liquidity < 50_000:
        add(
            "watch",
            f"Total liquidity across top pools is {_fmt_usd(liquidity)} — "
            "thin; exits depend on nobody else selling first.",
        )
    elif liquidity >= 500_000:
        add(
            "good",
            f"Total liquidity across top pools is {_fmt_usd(liquidity)} — deep.",
        )

    # --- Trading activity vs position size ------------------------------
    if volume is None:
        add("info", "24h volume was not reported by the API.")
    elif volume <= 0:
        add("watch", "No trading volume in the last 24h — the market looks dead.")
    elif sell > 0 and volume < sell:
        add(
            "watch",
            f"24h volume ({_fmt_usd(volume)}) is smaller than your "
            f"{_fmt_usd(sell)} position — you would be most of a day's "
            "trading on the way out.",
        )
    elif sell > 0 and volume >= sell * 10:
        add(
            "good",
            f"24h volume is {_fmt_usd(volume)}, at least 10x your position size.",
        )

    # --- Token authorities / honeypot -----------------------------------
    if metrics.get("is_honeypot") is True:
        add("avoid", "CoinGecko flags this token as a honeypot — sells may be blocked.")
    elif metrics.get("is_honeypot") == "unknown":
        add("info", "Honeypot status is unknown in CoinGecko data.")

    freeze = metrics.get("freeze_authority")
    if freeze == "yes":
        add(
            "avoid",
            "Freeze authority is still active — the issuer can freeze your "
            "token account and block your exit entirely.",
        )
    elif freeze == "no":
        add("good", "Freeze authority is revoked.")
    else:
        add("info", "Freeze authority status was not reported.")

    mint = metrics.get("mint_authority")
    if mint == "yes":
        add(
            "watch",
            "Mint authority is still active — supply can be inflated, "
            "diluting your position.",
        )
    elif mint == "no":
        add("good", "Mint authority is revoked — supply cannot be inflated.")
    else:
        add("info", "Mint authority status was not reported.")

    # --- Holder concentration -------------------------------------------
    top10 = metrics.get("top10_holder_pct")
    if top10 is None:
        add("info", "Holder distribution was not reported by the API.")
    elif top10 > 70:
        add(
            "watch",
            f"Top 10 holders control {top10:.1f}% of supply — one wallet "
            "selling can crash the price before you exit.",
        )
    elif top10 > 50:
        add(
            "watch",
            f"Top 10 holders control {top10:.1f}% of supply — concentrated.",
        )
    elif top10 <= 30:
        add(
            "good",
            f"Top 10 holders control {top10:.1f}% of supply — reasonably spread.",
        )

    dev = metrics.get("developer_holding_pct")
    if dev is not None and dev >= 10:
        add(
            "watch",
            f"Developer wallet holds {dev:.1f}% of supply — a dev sell "
            "would hit liquidity hard.",
        )

    holders = metrics.get("holder_count")
    if holders is not None and holders < 100:
        add("watch", f"Only {holders} holders — very early or abandoned.")

    # --- GT Score ---------------------------------------------------------
    gt = metrics.get("gt_score")
    if gt is not None:
        if gt < 30:
            add("watch", f"CoinGecko GT Score is low ({gt:.0f}/100).")
        elif gt >= 70:
            add("good", f"CoinGecko GT Score is {gt:.0f}/100.")

    # --- Pool structure ---------------------------------------------------
    pool_count = metrics.get("pool_count")
    if pool_count == 1:
        add(
            "info",
            "Only one pool found — exit depends on that single pool staying funded.",
        )
    age = metrics.get("oldest_pool_age_days")
    if age is not None and age < 1:
        add(
            "watch",
            "The oldest pool is less than a day old — liquidity can be "
            "pulled as fast as it arrived.",
        )

    severities = {r["severity"] for r in reasons}
    if "avoid" in severities:
        verdict = "Avoid"
    elif "watch" in severities:
        verdict = "Watch"
    else:
        verdict = "Buy"

    return {
        "verdict": verdict,
        "reasons": reasons,
        "disclaimer": (
            "Paper-only estimate from CoinGecko onchain data. 'Buy' means the "
            "exit looks feasible at this size and no major red flags were "
            "found — it is not a price prediction or financial advice."
        ),
    }
