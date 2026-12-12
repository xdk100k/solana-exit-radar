"""Vercel Python serverless entry point for Solana Exit Radar.

Vercel routes every ``/api/*`` request here (see ``vercel.json`` rewrites);
the static UI is served by Vercel from ``public/``. All JSON routing is
shared with the local server via ``radar.http_api`` so behaviour — demo
mode labelling, error handling, verdicts — is identical.

The CoinGecko API key comes only from the ``COINGECKO_API_KEY``
environment variable set in the Vercel project settings. It is never sent
to the browser and never printed.
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# Make the project root importable (the radar package lives next to api/).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from radar import http_api  # noqa: E402


class handler(BaseHTTPRequestHandler):
    server_version = "ExitRadar/1.0"

    def log_message(self, fmt, *args):  # keep function logs quiet
        pass

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        params = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        status, payload = http_api.handle_api(parsed.path, params)
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
