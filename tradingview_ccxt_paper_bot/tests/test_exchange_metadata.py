from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from tradingview_ccxt_paper_bot.bot.config import BotConfig, RiskConfig
from tradingview_ccxt_paper_bot.bot.engine import TradingEngine
from tradingview_ccxt_paper_bot.bot.exchange import CCXTBinanceAdapter
from tradingview_ccxt_paper_bot.bot.paper_broker import PaperBroker
from tradingview_ccxt_paper_bot.bot.webhook import handle_webhook


class FakeMetadataExchange:
    def __init__(self):
        self.load_markets_calls = 0

    def load_markets(self):
        self.load_markets_calls += 1
        return {
            "ETH/USDT": {
                "limits": {"cost": {"min": 10}},
                "precision": {"amount": 4, "price": 2},
            }
        }

    def market(self, symbol: str):
        return self.load_markets()[symbol]


def make_engine_with_market(tmp_path: Path, market_adapter) -> TradingEngine:
    config = BotConfig(
        webhook_passphrase="topsecret",
        allowed_symbols=["ETH/USDT"],
        quote_asset="USDT",
        paper_starting_balance=Decimal("1000"),
        journal_path=tmp_path / "journal.jsonl",
        dedup_store_path=tmp_path / "dedup.json",
        risk=RiskConfig(
            max_notional_per_trade=Decimal("100"),
            max_daily_loss=Decimal("50"),
            cooldown_minutes=5,
        ),
    )
    broker = PaperBroker(starting_balance=config.paper_starting_balance, quote_asset=config.quote_asset)
    return TradingEngine(config=config, broker=broker, market_adapter=market_adapter)


def test_fetch_symbol_rules_reads_min_notional_and_precision_steps():
    exchange = FakeMetadataExchange()
    adapter = CCXTBinanceAdapter(exchange)

    rules = adapter.fetch_symbol_rules("ETH/USDT")

    assert rules.min_notional == Decimal("10")
    assert rules.amount_step == Decimal("0.0001")
    assert rules.price_step == Decimal("0.01")
    assert exchange.load_markets_calls == 1


def test_engine_rejects_buy_below_exchange_min_notional(tmp_path: Path):
    adapter = CCXTBinanceAdapter(FakeMetadataExchange())
    engine = make_engine_with_market(tmp_path, adapter)

    result = handle_webhook(
        {
            "passphrase": "topsecret",
            "action": "buy",
            "symbol": "ETH/USDT",
            "price": 2000,
            "notional_usdt": 5,
            "timeframe": "1m",
        },
        engine,
    )

    assert result["status"] == "rejected"
    assert result["reason"] == "exchange_min_notional"


def test_engine_rejects_buy_with_invalid_exchange_price_precision(tmp_path: Path):
    adapter = CCXTBinanceAdapter(FakeMetadataExchange())
    engine = make_engine_with_market(tmp_path, adapter)

    result = handle_webhook(
        {
            "passphrase": "topsecret",
            "action": "buy",
            "symbol": "ETH/USDT",
            "price": "2000.123",
            "notional_usdt": 20,
            "timeframe": "1m",
        },
        engine,
    )

    assert result["status"] == "rejected"
    assert result["reason"] == "exchange_price_precision"
