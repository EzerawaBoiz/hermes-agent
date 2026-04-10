from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .config import BotConfig
from .engine import TradingEngine
from .exchange import build_execution_components
from .webhook import handle_webhook


def build_engine(config_path: str | Path) -> TradingEngine:
    config = BotConfig.from_yaml(config_path)
    engine, _market = build_execution_components(config)
    return engine


def make_handler(engine: TradingEngine):
    class WebhookHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, body: dict) -> None:
            payload = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_POST(self):  # noqa: N802
            if self.path != "/webhook":
                self._send_json(404, {"status": "error", "reason": "not_found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                payload = json.loads(raw.decode("utf-8")) if raw else {}
            except Exception:
                self._send_json(400, {"status": "error", "reason": "invalid_json"})
                return
            result = handle_webhook(payload, engine)
            status = 200 if result.get("status") != "error" else 400
            self._send_json(status, result)

        def do_GET(self):  # noqa: N802
            if self.path == "/health":
                self._send_json(200, {"status": "ok", "mode": "live" if engine.config.live_mode else "paper"})
                return
            self._send_json(404, {"status": "error", "reason": "not_found"})

        def log_message(self, format, *args):  # noqa: A003
            return

    return WebhookHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="TradingView -> Binance spot paper bot webhook server")
    parser.add_argument("--config", default="config.example.yaml", help="Path to YAML config")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8008)
    args = parser.parse_args()

    engine = build_engine(args.config)
    server = HTTPServer((args.host, args.port), make_handler(engine))
    print(f"Webhook server listening on http://{args.host}:{args.port}")
    print("POST /webhook for alerts, GET /health for status")
    server.serve_forever()


if __name__ == "__main__":
    main()
