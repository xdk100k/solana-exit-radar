import unittest

from radar.analyze import analyze_demo, validate_address, validate_size


class TestValidation(unittest.TestCase):
    def test_valid_solana_address(self):
        # BONK mint (well-known public address) as a format example.
        addr = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        self.assertEqual(validate_address(f"  {addr}  "), addr)

    def test_invalid_addresses_rejected(self):
        for bad in ["", "hello", "0x1234567890abcdef1234567890abcdef12345678",
                    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB26O",  # contains O
                    "a" * 60]:
            with self.assertRaises(ValueError, msg=bad):
                validate_address(bad)

    def test_size_validation(self):
        self.assertEqual(validate_size("1000"), 1000.0)
        for bad in ["", "abc", "0", "-100", "99999999"]:
            with self.assertRaises(ValueError, msg=bad):
                validate_size(bad)


class TestDemoScenarios(unittest.TestCase):
    def test_demo_is_clearly_labelled_sample(self):
        for scenario in ("liquid", "thin", "risky"):
            result = analyze_demo(scenario, 1000)
            self.assertEqual(result["data_source"], "demo")
            self.assertIn("SAMPLE", result["token"]["name"])
            self.assertIn("demo", result["endpoints_used"][0])

    def test_demo_verdicts_differ_by_scenario(self):
        self.assertEqual(analyze_demo("liquid", 1000)["decision"]["verdict"], "Buy")
        self.assertEqual(analyze_demo("thin", 1000)["decision"]["verdict"], "Watch")
        self.assertEqual(analyze_demo("risky", 1000)["decision"]["verdict"], "Avoid")

    def test_bigger_position_worsens_impact(self):
        small = analyze_demo("thin", 100)["exit"]["impact_pct"]
        big = analyze_demo("thin", 10_000)["exit"]["impact_pct"]
        self.assertGreater(big, small)

    def test_unknown_scenario_rejected(self):
        with self.assertRaises(ValueError):
            analyze_demo("nope", 1000)

    def test_ohlcv_shape(self):
        result = analyze_demo("liquid", 1000)
        self.assertEqual(len(result["ohlcv"]), 30)
        for candle in result["ohlcv"]:
            self.assertEqual(len(candle), 6)
            ts, o, h, l, c, v = candle
            self.assertGreaterEqual(h, max(o, c))
            self.assertLessEqual(l, min(o, c))


if __name__ == "__main__":
    unittest.main()
