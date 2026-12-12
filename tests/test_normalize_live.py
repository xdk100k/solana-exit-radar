"""Normalization tests using fixtures shaped like real CoinGecko payloads.

Shapes verified against the live Analyst API on 12 Dec 2026 (BONK):
- numeric fields arrive as strings ("price_usd": "0.000001918...")
- top pools arrive in `included`, type "pool", dex id under relationships
- mint/freeze authority are "yes"/"no" strings
- is_honeypot is a "yes"/"no"/"unknown" string (BONK: "unknown")
- holders.distribution_percentage.top_10 is a string percentage
- gt_score is a float, developer_holding_percentage a string
- ohlcv_list is newest-first [ts, open, high, low, close, volume]

Fixture values below are trimmed public BONK market data; no API key or
personal data is involved.
"""

import copy
import unittest

from radar.analyze import _normalize_live
from radar.decision import decide

TOKEN_PAYLOAD = {
    "data": {
        "id": "solana_DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        "type": "token",
        "attributes": {
            "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
            "name": "Bonk",
            "symbol": "Bonk",
            "decimals": 5,
            "price_usd": "0.000001918714221",
            "fdv_usd": "168835825.968599",
            "market_cap_usd": "168835825.980562",
            "total_reserve_in_usd": "1296712.6449863475507491764365277746818567562",
            "volume_usd": {"h24": "248838.610295545"},
        },
    },
    "included": [
        {
            "id": "solana_5zpyutJu9ee6jFymDGoK7F6S5Kczqtc9FomP3ueKuyA9",
            "type": "pool",
            "attributes": {
                "address": "5zpyutJu9ee6jFymDGoK7F6S5Kczqtc9FomP3ueKuyA9",
                "name": "Bonk / SOL",
                "pool_created_at": "2026-05-01T00:00:04Z",
                "reserve_in_usd": "184158.057",
                "volume_usd": {"h24": "100651.71945909"},
            },
            "relationships": {
                "base_token": {"data": {"id": "solana_DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "type": "token"}},
                "quote_token": {"data": {"id": "solana_So11111111111111111111111111111111111111112", "type": "token"}},
                "dex": {"data": {"id": "orca", "type": "dex"}},
            },
        },
        {
            "id": "solana_pool2",
            "type": "pool",
            "attributes": {
                "address": "pool2address",
                "name": "Bonk / USDC",
                "pool_created_at": "2026-05-01T01:08:20Z",
                "reserve_in_usd": "194003.8228",
                "volume_usd": {"h24": "80173.4191608115"},
            },
            "relationships": {"dex": {"data": {"id": "raydium", "type": "dex"}}},
        },
        # Non-pool included items must be ignored.
        {"id": "solana_x", "type": "token", "attributes": {}},
    ],
}

INFO_PAYLOAD = {
    "data": {
        "id": "solana_DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        "type": "token_info",
        "attributes": {
            "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
            "name": "Bonk",
            "symbol": "Bonk",
            "mint_authority": "no",
            "freeze_authority": "no",
            "is_honeypot": "unknown",
            "developer_holding_percentage": "0.0",
            "gt_score": 54.51208441558442,
            "holders": {
                "count": 1015292,
                "distribution_percentage": {
                    "top_10": "40.3921",
                    "11_20": "9.7831",
                    "21_40": "11.6806",
                    "rest": "38.1442",
                },
                "last_updated": "2026-12-12T04:51:32Z",
            },
        },
    }
}

OHLCV_PAYLOAD = {
    "data": {
        "id": "x",
        "type": "ohlcv",
        "attributes": {
            "ohlcv_list": [
                [1797033600, 1.89e-06, 1.93e-06, 1.88e-06, 1.918e-06, 17365.8],
                [1796947200, 1.865e-06, 1.897e-06, 1.82e-06, 1.89e-06, 110184.7],
            ]
        },
    }
}


class TestNormalizeLivePayload(unittest.TestCase):
    def setUp(self):
        self.token, self.pools, self.info, self.ohlcv = _normalize_live(
            copy.deepcopy(TOKEN_PAYLOAD),
            copy.deepcopy(INFO_PAYLOAD),
            copy.deepcopy(OHLCV_PAYLOAD),
        )

    def test_token_string_numbers_become_floats(self):
        self.assertAlmostEqual(self.token["price_usd"], 1.918714221e-06)
        self.assertAlmostEqual(self.token["volume_24h_usd"], 248838.61, places=2)
        self.assertAlmostEqual(
            self.token["total_reserve_in_usd"], 1296712.64, places=2
        )

    def test_included_pools_extracted_sorted_and_dex_resolved(self):
        self.assertEqual(len(self.pools), 2)  # token item ignored
        self.assertEqual(self.pools[0]["name"], "Bonk / USDC")  # deeper first
        self.assertEqual(self.pools[0]["dex"], "raydium")
        self.assertEqual(self.pools[1]["dex"], "orca")
        self.assertAlmostEqual(self.pools[1]["reserve_in_usd"], 184158.057)

    def test_info_fields(self):
        self.assertEqual(self.info["mint_authority"], "no")
        self.assertEqual(self.info["freeze_authority"], "no")
        self.assertEqual(self.info["is_honeypot"], "unknown")
        self.assertEqual(self.info["holder_count"], 1015292)
        self.assertAlmostEqual(self.info["top10_holder_pct"], 40.3921)
        self.assertAlmostEqual(self.info["developer_holding_pct"], 0.0)
        self.assertAlmostEqual(self.info["gt_score"], 54.512, places=3)

    def test_ohlcv_sorted_oldest_first(self):
        self.assertEqual([c[0] for c in self.ohlcv], [1796947200, 1797033600])

    def test_missing_info_payload_is_not_reported_not_safe(self):
        _, _, info, ohlcv = _normalize_live(
            copy.deepcopy(TOKEN_PAYLOAD), {}, {}
        )
        self.assertIsNone(info["mint_authority"])
        self.assertIsNone(info["is_honeypot"])
        self.assertIsNone(info["holder_count"])
        self.assertEqual(ohlcv, [])


class TestHoneypotAndAuthorityVariants(unittest.TestCase):
    """The live API uses strings; a "yes" honeypot must still force Avoid."""

    def _info_with(self, **overrides):
        payload = copy.deepcopy(INFO_PAYLOAD)
        payload["data"]["attributes"].update(overrides)
        return _normalize_live(
            copy.deepcopy(TOKEN_PAYLOAD), payload, {}
        )[2]

    def test_honeypot_yes_string_becomes_true_and_forces_avoid(self):
        info = self._info_with(is_honeypot="yes")
        self.assertIs(info["is_honeypot"], True)
        result = decide({
            "impact_pct": 0.1, "total_reserve_in_usd": 1_000_000,
            "volume_24h_usd": 1_000_000, "sell_usd": 1000,
            "mint_authority": "no", "freeze_authority": "no",
            "is_honeypot": info["is_honeypot"],
            "top10_holder_pct": 10.0, "holder_count": 5000,
            "developer_holding_pct": 0.0, "gt_score": 90.0,
            "pool_count": 3, "oldest_pool_age_days": 300,
        })
        self.assertEqual(result["verdict"], "Avoid")

    def test_honeypot_no_string_becomes_false(self):
        self.assertIs(self._info_with(is_honeypot="no")["is_honeypot"], False)

    def test_authority_booleans_and_case(self):
        info = self._info_with(mint_authority=True, freeze_authority="NO")
        self.assertEqual(info["mint_authority"], "yes")
        self.assertEqual(info["freeze_authority"], "no")

    def test_authority_garbage_becomes_none(self):
        info = self._info_with(mint_authority="maybe", freeze_authority=None)
        self.assertIsNone(info["mint_authority"])
        self.assertIsNone(info["freeze_authority"])


if __name__ == "__main__":
    unittest.main()
