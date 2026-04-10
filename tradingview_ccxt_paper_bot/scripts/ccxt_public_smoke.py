from __future__ import annotations

import argparse
import os
from decimal import Decimal
from typing import Any, Callable

import ccxt

from tradingview_ccxt_paper_bot.bot.exchange import CCXTBinanceAdapter


def get_exchange_credentials(api_key: str | None, api_secret: str | None) -> tuple[str, str]:
    resolved_key = api_key or os.getenv("EXCHANGE_API_KEY") or os.getenv("BINANCE_API_KEY") or ""
    resolved_secret = api_secret or os.getenv("EXCHANGE_API_SECRET") or os.getenv("BINANCE_API_SECRET") or ""
    return resolved_key, resolved_secret


def build_exchange(
    sandbox: bool,
    api_key: str = "",
    api_secret: str = "",
    exchange_factory: Callable[[dict[str, Any]], Any] | None = None,
):
    params: dict[str, Any] = {"enableRateLimit": True}
    if api_key:
        params["apiKey"] = api_key
    if api_secret:
        params["secret"] = api_secret
    factory = exchange_factory or ccxt.binance
    exchange = factory(params)
    if sandbox and hasattr(exchange, "set_sandbox_mode"):
        exchange.set_sandbox_mode(True)
    return exchange


def fetch_public_summary(symbol: str, sandbox: bool) -> dict[str, str | bool]:
    adapter = CCXTBinanceAdapter(build_exchange(sandbox=sandbox))
    last_price = adapter.fetch_last_price(symbol)
    if not isinstance(last_price, Decimal):
        raise TypeError(f"Expected Decimal price, got {type(last_price).__name__}")
    return {
        "exchange": "binance",
        "symbol": symbol,
        "sandbox": sandbox,
        "last_price": str(last_price),
    }


def fetch_balance_summary(
    sandbox: bool,
    api_key: str,
    api_secret: str,
    exchange_factory: Callable[[dict[str, Any]], Any] | None = None,
) -> dict[str, object]:
    adapter = CCXTBinanceAdapter(
        build_exchange(
            sandbox=sandbox,
            api_key=api_key,
            api_secret=api_secret,
            exchange_factory=exchange_factory,
        )
    )
    balances = adapter.fetch_balances()
    return {
        "exchange": "binance",
        "sandbox": sandbox,
        "balances": {asset: str(amount) for asset, amount in sorted(balances.items())},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="CCXT Binance smoke check")
    parser.add_argument("--symbol", default="ETH/USDT", help="Market symbol to fetch")
    parser.add_argument(
        "--sandbox",
        action="store_true",
        help="Use Binance sandbox/testnet endpoints when supported",
    )
    parser.add_argument(
        "--balances",
        action="store_true",
        help="Use authenticated balance read instead of public ticker read",
    )
    parser.add_argument("--api-key", default=None, help="Optional exchange API key override")
    parser.add_argument("--api-secret", default=None, help="Optional exchange API secret override")
    args = parser.parse_args()

    if args.balances:
        api_key, api_secret = get_exchange_credentials(args.api_key, args.api_secret)
        if not api_key or not api_secret:
            print(
                {
                    "status": "skipped",
                    "reason": "missing_credentials",
                    "env_vars": [
                        "EXCHANGE_API_KEY",
                        "EXCHANGE_API_SECRET",
                        "BINANCE_API_KEY",
                        "BINANCE_API_SECRET",
                    ],
                }
            )
            return
        print(fetch_balance_summary(args.sandbox, api_key=api_key, api_secret=api_secret))
        return

    print(fetch_public_summary(args.symbol, args.sandbox))


if __name__ == "__main__":
    main()
