import math
import unittest

from radar.impact import (
    estimate_exit,
    impact_for_sell,
    max_sell_for_impact,
    quote_side_usd,
)


class TestImpactMath(unittest.TestCase):
    def test_quote_side_is_half_of_reserve(self):
        self.assertEqual(quote_side_usd(200_000), 100_000)
        self.assertEqual(quote_side_usd(0), 0.0)
        self.assertEqual(quote_side_usd(None), 0.0)

    def test_tiny_sell_has_near_zero_impact(self):
        result = impact_for_sell(10, 1_000_000)
        self.assertAlmostEqual(result["impact_pct"], 100 * 10 / 1_000_010, places=9)
        self.assertAlmostEqual(result["received_usd"], 1_000_000 * 10 / 1_000_010, places=6)

    def test_sell_equal_to_quote_reserve(self):
        # S = Q -> received = Q/2, impact = 50%, marginal price falls 75%.
        result = impact_for_sell(50_000, 50_000)
        self.assertAlmostEqual(result["received_usd"], 25_000)
        self.assertAlmostEqual(result["impact_pct"], 50.0)
        self.assertAlmostEqual(result["marginal_price_change_pct"], -75.0)

    def test_known_value(self):
        # Sell $1,000 into Q=$19,250 (reserve $38,500): impact = 1000/20250.
        result = impact_for_sell(1_000, 19_250)
        self.assertAlmostEqual(result["impact_pct"], 100 * 1000 / 20250, places=9)
        self.assertAlmostEqual(result["received_usd"], 19_250 * 1000 / 20250, places=6)

    def test_zero_liquidity_means_total_loss(self):
        result = impact_for_sell(1_000, 0)
        self.assertEqual(result["received_usd"], 0.0)
        self.assertEqual(result["impact_pct"], 100.0)

    def test_nonpositive_sell_rejected(self):
        with self.assertRaises(ValueError):
            impact_for_sell(0, 100_000)
        with self.assertRaises(ValueError):
            impact_for_sell(-5, 100_000)

    def test_max_sell_inverts_impact(self):
        q = 123_456
        for target in (0.5, 2.0, 5.0, 15.0, 50.0):
            sell = max_sell_for_impact(target, q)
            result = impact_for_sell(sell, q)
            self.assertAlmostEqual(result["impact_pct"], target, places=9)

    def test_max_sell_zero_liquidity(self):
        self.assertEqual(max_sell_for_impact(2.0, 0), 0.0)


class TestEstimateExit(unittest.TestCase):
    POOLS = [
        {"name": "A/SOL", "dex": "raydium", "address": "poolA",
         "reserve_in_usd": 1_720_000},
        {"name": "A/USDC", "dex": "orca", "address": "poolB",
         "reserve_in_usd": 730_000},
    ]

    def test_combined_uses_total_reserve(self):
        est = estimate_exit(10_000, self.POOLS)
        self.assertEqual(est["total_reserve_in_usd"], 2_450_000)
        self.assertEqual(est["combined_quote_side_usd"], 1_225_000)
        expected_impact = 100 * 10_000 / (1_225_000 + 10_000)
        self.assertAlmostEqual(est["impact_pct"], expected_impact, places=9)

    def test_fee_applied_after_impact_and_reported_separately(self):
        est = estimate_exit(10_000, self.POOLS, fee_pct=0.25)
        self.assertAlmostEqual(
            est["assumed_fee_usd"], est["gross_received_usd"] * 0.0025, places=9
        )
        self.assertAlmostEqual(
            est["net_received_usd"],
            est["gross_received_usd"] - est["assumed_fee_usd"],
            places=9,
        )
        self.assertGreater(est["total_cost_pct"], est["impact_pct"])
        self.assertLess(est["net_received_usd"], 10_000)

    def test_solo_pool_impact_worse_than_combined(self):
        est = estimate_exit(10_000, self.POOLS)
        for pool in est["per_pool"]:
            self.assertGreater(pool["impact_pct_if_solo"], est["impact_pct"])

    def test_no_pools(self):
        est = estimate_exit(1_000, [])
        self.assertEqual(est["impact_pct"], 100.0)
        self.assertEqual(est["net_received_usd"], 0.0)
        self.assertEqual(est["max_sell_2pct_usd"], 0.0)

    def test_assumptions_documented(self):
        est = estimate_exit(1_000, self.POOLS)
        self.assertTrue(any("Constant-product" in a for a in est["assumptions"]))
        self.assertTrue(any("not a swap quote" in a for a in est["assumptions"]))


if __name__ == "__main__":
    unittest.main()
