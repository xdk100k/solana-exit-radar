"""Tests for the shared HTTP API routing and the Vercel adapter.

No network and no API key: the environment is scrubbed of COINGECKO_API_KEY
so live mode is unavailable and only demo/health/error paths run.
"""

import importlib.util
import os
import unittest
from pathlib import Path
from unittest import mock

from radar import http_api

ROOT = Path(__file__).resolve().parent.parent
NO_KEY_ENV = {k: v for k, v in os.environ.items() if k != "COINGECKO_API_KEY"}


def load_vercel_handler():
    spec = importlib.util.spec_from_file_location(
        "vercel_index", ROOT / "api" / "index.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.handler


class HandleApiTests(unittest.TestCase):
    def test_health_without_key(self):
        with mock.patch.dict(os.environ, NO_KEY_ENV, clear=True):
            status, payload = http_api.handle_api("/api/health", {})
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertFalse(payload["live_mode_available"])

    def test_demo_is_labelled_sample(self):
        status, payload = http_api.handle_api(
            "/api/demo", {"scenario": "liquid", "size_usd": "1000"}
        )
        self.assertEqual(status, 200)
        text = str(payload)
        self.assertIn("SAMPLE", text)

    def test_demo_bad_scenario_is_400(self):
        status, payload = http_api.handle_api(
            "/api/demo", {"scenario": "nope", "size_usd": "1000"}
        )
        self.assertEqual(status, 400)
        self.assertIn("error", payload)

    def test_analyze_invalid_address_is_400(self):
        status, payload = http_api.handle_api(
            "/api/analyze", {"address": "not-an-address", "size_usd": "1000"}
        )
        self.assertEqual(status, 400)
        self.assertIn("error", payload)

    def test_unknown_route_is_404(self):
        status, payload = http_api.handle_api("/api/whatever", {})
        self.assertEqual(status, 404)
        self.assertIn("error", payload)


class VercelAdapterTests(unittest.TestCase):
    def test_handler_class_exists(self):
        from http.server import BaseHTTPRequestHandler

        handler = load_vercel_handler()
        self.assertTrue(issubclass(handler, BaseHTTPRequestHandler))
        self.assertTrue(hasattr(handler, "do_GET"))

    def test_vercel_json_rewrites_api(self):
        import json

        config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
        rewrites = config["rewrites"]
        self.assertTrue(
            any(r["destination"] == "/api/index.py" for r in rewrites)
        )

    def test_public_ui_present(self):
        for name in ("index.html", "app.js", "style.css"):
            self.assertTrue((ROOT / "public" / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
