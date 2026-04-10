from __future__ import annotations

import argparse
from decimal import Decimal

from tradingview_ccxt_paper_bot.bot.config import BotConfig
from tradingview_ccxt_paper_bot.bot.exchange import CCXTBinanceAdapter
from tradingview_ccxt_paper_bot.bot.live_execution import build_live_order_preview, execute_live_market_order
from tradingview_ccxt_paper_bot.scripts.ccxt_public_smoke import build_exchange, get_exchange_credentials


def main() -> None:
    parser = argparse.ArgumentParser(description="Explicit live-order preview/submit helper")
    parser.add_argument("--config", default="config.example.yaml", help="Path to YAML config")
    parser.add_argument("--symbol", required=True, help="Symbol like ETH/USDT")
    parser.add_argument("--side", required=True, choices=["buy", "sell"], help="Order side")
    parser.add_argument("--notional-usdt", type=Decimal, default=None, help="Quote notional for buy preview")
    parser.add_argument("--base-amount", type=Decimal, default=None, help="Base amount for sell or explicit execution")
    parser.add_argument("--sandbox", action="store_true", help="Use Binance sandbox/testnet")
    parser.add_argument("--execute", action="store_true", help="Actually submit the market order")
    parser.add_argument("--confirm-live", action="store_true", help="Required with --execute to allow submission")
    args = parser.parse_args()

    config = BotConfig.from_yaml(args.config)
    api_key, api_secret = get_exchange_credentials(config.exchange_api_key, config.exchange_api_secret)
    exchange = build_exchange(sandbox=args.sandbox, api_key=api_key, api_secret=api_secret)
    adapter = CCXTBinanceAdapter(exchange)

    preview = build_live_order_preview(
        config,
        adapter,
        symbol=args.symbol,
        side=args.side,
        notional_usdt=args.notional_usdt,
        base_amount=args.base_amount,
    )

    if not args.execute:
        print(preview)
        return

    resolved_base_amount = args.base_amount
    if resolved_base_amount is None:
        resolved_base_amount = Decimal(preview["base_amount"])

    result = execute_live_market_order(
        config,
        adapter,
        symbol=args.symbol,
        side=args.side,
        base_amount=resolved_base_amount,
        confirm_live=args.confirm_live,
    )
    print({**preview, **result})


if __name__ == "__main__":
    main()
