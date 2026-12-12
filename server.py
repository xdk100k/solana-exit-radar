#!/usr/bin/env python3
"""Solana Exit Radar — zero-dependency backend (Python 3.10+ stdlib only).

Serves the static UI and proxies CoinGecko onchain API calls so the API key
stays on the server. Run:

    COINGECKO_API_KEY=your_key python3 server.py        # live mode
    python3 server.py                                   # demo mode only

Then open http://localhost:8000

Environment variables:
    COINGECKO_API_KEY   Analyst (pro) or demo key. Never commit this.
    COINGECKO_API_TIER  "pro" (default, Analyst+) or "demo".
    PORT                Port to listen on (default 8000).
    HOST                Interface to bind (default 0.0.0.0 for hosting).

A local .env file (see .env.example) is loaded if present; real environment
variables take precedence.
"""

from __future__ import annotations

import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from radar import analyze, coingecko

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"


def load_dotenv() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name, value = name.strip(), value.strip().strip('"').strip("'")
        os.environ.setdefault(name, value)


class Handler(SimpleHTTPRequestHandler):
    server_version = "ExitRadar/1.0"

    def log_message(self, fmt, *args):  # keep logs quiet but useful
        print(f"{self.address_string()} - {fmt % args}")

    # -- helpers ---------------------------------------------------------
    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, message: str, status: int) -> None:
        self._send_json({"error": message}, status=status)

    # -- routing ---------------------------------------------------------
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        params = {k: v[0] for k, v in parse_qs(parsed.query).items()}

        if path == "/api/health":
            self._send_json(
                {
                    "status": "ok",
                    "live_mode_available": coingecko.has_api_key(),
                    "api_tier": os.environ.get("COINGECKO_API_TIER", "pro"),
                }
            )
            return

        if path == "/api/analyze":
            self._handle_analyze(params)
            return

        if path == "/api/demo":
            self._handle_demo(params)
            return

        # Static files (index.html at /)
        if path == "/":
            path = "/index.html"
        file_path = (STATIC / path.lstrip("/")).resolve()
        if STATIC not in file_path.parents and file_path != STATIC:
            self._send_error_json("Not found", 404)
            return
        if not file_path.is_file():
            self._send_error_json("Not found", 404)
            return
        self.path = "/" + str(file_path.relative_to(STATIC))
        super().do_GET()

    def _handle_analyze(self, params: dict) -> None:
        try:
            result = analyze.analyze_live(
                params.get("address", ""), params.get("size_usd", "")
            )
        except ValueError as exc:
            self._send_error_json(str(exc), 400)
            return
        except coingecko.CoinGeckoError as exc:
            self._send_error_json(exc.message, exc.status)
            return
        self._send_json(result)

    def _handle_demo(self, params: dict) -> None:
        try:
            result = analyze.analyze_demo(
                params.get("scenario", "liquid"), params.get("size_usd", "1000")
            )
        except ValueError as exc:
            self._send_error_json(str(exc), 400)
            return
        self._send_json(result)


def main() -> None:
    load_dotenv()
    os.chdir(STATIC)  # SimpleHTTPRequestHandler serves from cwd
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0")
    server = ThreadingHTTPServer((host, port), Handler)
    mode = "live + demo" if coingecko.has_api_key() else "DEMO ONLY (no API key set)"
    print(f"Solana Exit Radar listening on http://{host}:{port}  [{mode}]")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
