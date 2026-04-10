from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from tradingview_ccxt_paper_bot.bot.config import BotConfig, RiskConfig
from tradingview_ccxt_paper_bot.bot.engine import TradingEngine
from tradingview_ccxt_paper_bot.bot.paper_broker import PaperBroker
from tradingview_ccxt_paper_bot.bot.webhook import handle_webhook


def make_engine(tmp_path: Path, **overrides) -> TradingEngine:
    config = BotConfig(
        webhook_passphrase="topsecret",
        allowed_symbols=["ETH/USDT"],
        quote_asset="USDT",
        paper_starting_balance=Decimal("1000"),
        journal_path=tmp_path / "journal.jsonl",
        dedup_store_path=tmp_path / "dedup.json",
        risk=RiskConfig(
            max_notional_per_trade=Decimal("100"),
            max_daily_loss=Decimal("500"),
            cooldown_minutes=0,
            circuit_breaker_max_consecutive_losses=2,
        ),
        **overrides,
    )
    broker = PaperBroker(starting_balance=config.paper_starting_balance, quote_asset=config.quote_asset)
    return TradingEngine(config=config, broker=broker)


def payload_buy(**extra):
    data = {
        "passphrase": "topsecret",
        "action": "buy",
        "symbol": "ETH/USDT",
        "price": 2000,
        "notional_usdt": 100,
        "timeframe": "1m",
    }
    data.update(extra)
    return data


def payload_sell(**extra):
    data = {
        "passphrase": "topsecret",
        "action": "sell",
        "symbol": "ETH/USDT",
        "price": 1900,
        "size_pct": 100,
        "timeframe": "1m",
    }
    data.update(extra)
    return data


def test_manual_kill_switch_rejects_trades(tmp_path: Path):
    engine = make_engine(tmp_path, kill_switch_enabled=True)

    result = handle_webhook(payload_buy(), engine)

    assert result["status"] == "rejected"
    assert result["reason"] == "kill_switch_active"


def test_circuit_breaker_trips_after_configured_consecutive_losses(tmp_path: Path):
    engine = make_engine(tmp_path)

    handle_webhook(payload_buy(alert_id="buy-1"), engine)
    first_loss = handle_webhook(payload_sell(alert_id="sell-1"), engine)
    handle_webhook(payload_buy(alert_id="buy-2"), engine)
    second_loss = handle_webhook(payload_sell(alert_id="sell-2"), engine)
    blocked = handle_webhook(payload_buy(alert_id="buy-3"), engine)

    assert first_loss["status"] == "filled"
    assert second_loss["status"] == "filled"
    assert blocked["status"] == "rejected"
    assert blocked["reason"] == "circuit_breaker_active"


def test_profitable_sell_resets_consecutive_loss_counter(tmp_path: Path):
    engine = make_engine(tmp_path)

    handle_webhook(payload_buy(alert_id="buy-1"), engine)
    handle_webhook(payload_sell(alert_id="sell-loss-1", price=1900), engine)
    handle_webhook(payload_buy(alert_id="buy-2"), engine)
    profit = handle_webhook(payload_sell(alert_id="sell-profit-1", price=2100), engine)
    handle_webhook(payload_buy(alert_id="buy-3"), engine)
    loss_after_reset = handle_webhook(payload_sell(alert_id="sell-loss-2", price=1900), engine)
    still_allowed = handle_webhook(payload_buy(alert_id="buy-4"), engine)

    assert profit["status"] == "filled"
    assert loss_after_reset["status"] == "filled"
    assert still_allowed["status"] == "filled"
