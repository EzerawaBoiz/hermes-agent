from decimal import Decimal

import pytest

from tradingview_ccxt_paper_bot.bot.config import BotConfig, RiskConfig
from tradingview_ccxt_paper_bot.bot.engine import TradingEngine
from tradingview_ccxt_paper_bot.bot.paper_broker import PaperBroker
from tradingview_ccxt_paper_bot.bot.webhook import handle_webhook


def make_engine() -> TradingEngine:
    config = BotConfig(
        webhook_passphrase="topsecret",
        allowed_symbols=["ETH/USDT"],
        quote_asset="USDT",
        paper_starting_balance=Decimal("1000"),
        risk=RiskConfig(
            max_notional_per_trade=Decimal("100"),
            max_daily_loss=Decimal("50"),
            cooldown_minutes=5,
        ),
    )
    broker = PaperBroker(starting_balance=config.paper_starting_balance, quote_asset=config.quote_asset)
    return TradingEngine(config=config, broker=broker)


def test_buy_signal_executes_paper_trade():
    engine = make_engine()
    payload = {
        "passphrase": "topsecret",
        "action": "buy",
        "symbol": "ETH/USDT",
        "price": 2000,
        "notional_usdt": 100,
        "timeframe": "1m",
        "source": "tradingview",
    }

    result = handle_webhook(payload, engine)

    assert result["status"] == "filled"
    assert result["side"] == "buy"
    assert result["symbol"] == "ETH/USDT"
    assert result["base_filled"] == "0.05"
    balances = engine.broker.get_balances()
    assert balances["USDT"] == Decimal("900")
    assert balances["ETH"] == Decimal("0.05")


def test_sell_signal_closes_existing_spot_position():
    engine = make_engine()
    handle_webhook(
        {
            "passphrase": "topsecret",
            "action": "buy",
            "symbol": "ETH/USDT",
            "price": 2000,
            "notional_usdt": 100,
            "timeframe": "1m",
        },
        engine,
    )

    result = handle_webhook(
        {
            "passphrase": "topsecret",
            "action": "sell",
            "symbol": "ETH/USDT",
            "price": 2500,
            "size_pct": 100,
            "timeframe": "5m",
        },
        engine,
    )

    assert result["status"] == "filled"
    assert result["side"] == "sell"
    balances = engine.broker.get_balances()
    assert balances["ETH"] == Decimal("0")
    assert balances["USDT"] == Decimal("1025.00")


def test_wrong_passphrase_is_rejected():
    engine = make_engine()

    result = handle_webhook(
        {
            "passphrase": "wrong",
            "action": "buy",
            "symbol": "ETH/USDT",
            "price": 2000,
            "notional_usdt": 100,
        },
        engine,
    )

    assert result["status"] == "rejected"
    assert result["reason"] == "invalid_passphrase"


def test_trade_above_risk_limit_is_rejected():
    engine = make_engine()

    result = handle_webhook(
        {
            "passphrase": "topsecret",
            "action": "buy",
            "symbol": "ETH/USDT",
            "price": 2000,
            "notional_usdt": 150,
        },
        engine,
    )

    assert result["status"] == "rejected"
    assert result["reason"] == "max_notional_exceeded"


def test_sell_without_position_is_rejected():
    engine = make_engine()

    result = handle_webhook(
        {
            "passphrase": "topsecret",
            "action": "sell",
            "symbol": "ETH/USDT",
            "price": 2000,
            "size_pct": 100,
        },
        engine,
    )

    assert result["status"] == "rejected"
    assert result["reason"] == "no_position"
