import unittest

from radar.decision import decide

HEALTHY = {
    "impact_pct": 0.8,
    "total_reserve_in_usd": 2_450_000,
    "volume_24h_usd": 1_180_000,
    "sell_usd": 10_000,
    "mint_authority": "no",
    "freeze_authority": "no",
    "is_honeypot": False,
    "top10_holder_pct": 21.4,
    "holder_count": 48_210,
    "developer_holding_pct": 0.8,
    "gt_score": 82.0,
    "pool_count": 2,
    "oldest_pool_age_days": 270,
}


def severities(result):
    return {r["severity"] for r in result["reasons"]}


class TestDecision(unittest.TestCase):
    def test_healthy_token_is_buy(self):
        result = decide(dict(HEALTHY))
        self.assertEqual(result["verdict"], "Buy")
        self.assertNotIn("watch", severities(result))
        self.assertNotIn("avoid", severities(result))
        self.assertIn("good", severities(result))

    def test_freeze_authority_forces_avoid(self):
        result = decide({**HEALTHY, "freeze_authority": "yes"})
        self.assertEqual(result["verdict"], "Avoid")

    def test_honeypot_forces_avoid(self):
        result = decide({**HEALTHY, "is_honeypot": True})
        self.assertEqual(result["verdict"], "Avoid")

    def test_huge_impact_forces_avoid(self):
        result = decide({**HEALTHY, "impact_pct": 22.0})
        self.assertEqual(result["verdict"], "Avoid")

    def test_dust_liquidity_forces_avoid(self):
        result = decide({**HEALTHY, "total_reserve_in_usd": 6_800})
        self.assertEqual(result["verdict"], "Avoid")

    def test_mint_authority_caps_at_watch(self):
        result = decide({**HEALTHY, "mint_authority": "yes"})
        self.assertEqual(result["verdict"], "Watch")

    def test_moderate_impact_caps_at_watch(self):
        result = decide({**HEALTHY, "impact_pct": 8.0})
        self.assertEqual(result["verdict"], "Watch")

    def test_concentrated_holders_cap_at_watch(self):
        result = decide({**HEALTHY, "top10_holder_pct": 78.3})
        self.assertEqual(result["verdict"], "Watch")

    def test_volume_below_position_caps_at_watch(self):
        result = decide({**HEALTHY, "volume_24h_usd": 5_000})
        self.assertEqual(result["verdict"], "Watch")

    def test_missing_data_is_reported_not_treated_as_safe(self):
        result = decide({"sell_usd": 1_000, "impact_pct": 1.0,
                         "total_reserve_in_usd": 500_000,
                         "volume_24h_usd": 100_000, "pool_count": 2})
        texts = " ".join(r["text"] for r in result["reasons"])
        self.assertIn("not reported", texts)

    def test_every_reason_has_text_and_known_severity(self):
        result = decide(dict(HEALTHY))
        for reason in result["reasons"]:
            self.assertIn(reason["severity"], {"good", "info", "watch", "avoid"})
            self.assertTrue(reason["text"].strip())

    def test_disclaimer_present(self):
        self.assertIn("not a price prediction", decide(dict(HEALTHY))["disclaimer"])


if __name__ == "__main__":
    unittest.main()
