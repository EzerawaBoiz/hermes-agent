from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from tradingview_ccxt_paper_bot.bot.config import BotConfig, RiskConfig
from tradingview_ccxt_paper_bot.bot.engine import TradingEngine
from tradingview_ccxt_paper_bot.bot.exchange import CCXTBinanceAdapter, build_execution_components
from tradingview_ccxt_paper_bot.bot.journal import JsonlJournal
from tradingview_ccxt_paper_bot.bot.paper_broker import PaperBroker
from tradingview_ccxt_paper_bot.bot.webhook import handle_webhook


class FakeExchange:
    def __init__(self):
        self.sandbox_enabled = False
        self.balance_calls = 0
        self.ticker_calls = 0

    def set_sandbox_mode(self, enabled: bool):
        self.sandbox_enabled = enabled

    def fetch_balance(self):
        self.balance_calls += 1
        return {"free": {"USDT": 123.45, "ETH": 0.5}}

    def fetch_ticker(self, symbol: str):
        self.ticker_calls += 1
        return {"symbol": symbol, "last": 2100.12}


def make_engine(tmp_path: Path, **overrides) -> TradingEngine:
    config = BotConfig(
        webhook_passphrase="topsecret",
        allowed_symbols=["ETH/USDT"],
        quote_asset="USDT",
        paper_starting_balance=Decimal("1000"),
        journal_path=tmp_path / "journal.jsonl",
        dedup_store_path=tmp_path / "dedup.json",
        auth_window_seconds=90,
        risk=RiskConfig(
            max_notional_per_trade=Decimal("100"),
            max_daily_loss=Decimal("50"),
            cooldown_minutes=5,
        ),
        **overrides,
    )
    broker = PaperBroker(starting_balance=config.paper_starting_balance, quote_asset=config.quote_asset)
    journal = JsonlJournal(config.journal_path)
    return TradingEngine(config=config, broker=broker, journal=journal)


def payload_now(**extra):
    base = {
        "passphrase": "topsecret",
        "action": "buy",
        "symbol": "ETH/USDT",
        "price": 2000,
        "notional_usdt": 100,
        "timeframe": "1m",
        "alert_id": "alert-1",
        "timestamp": datetime.now(UTC).isoformat(),
        "source": "tradingview",
    }
    base.update(extra)
    return base


def test_stale_timestamp_is_rejected(tmp_path: Path):
    engine = make_engine(tmp_path)
    stale = datetime.now(UTC) - timedelta(minutes=10)

    result = handle_webhook(payload_now(timestamp=stale.isoformat()), engine)

    assert result["status"] == "rejected"
    assert result["reason"] == "stale_timestamp"


def test_duplicate_alert_id_is_rejected(tmp_path: Path):
    engine = make_engine(tmp_path)

    first = handle_webhook(payload_now(alert_id="dup-1"), engine)
    second = handle_webhook(payload_now(alert_id="dup-1"), engine)

    assert first["status"] == "filled"
    assert second["status"] == "rejected"
    assert second["reason"] == "duplicate_alert"


def test_journal_writes_result_records(tmp_path: Path):
    engine = make_engine(tmp_path)

    handle_webhook(payload_now(alert_id="journal-1"), engine)

    content = (tmp_path / "journal.jsonl").read_text(encoding="utf-8")
    assert '"alert_id": "journal-1"' in content
    assert '"status": "filled"' in content
    assert '"symbol": "ETH/USDT"' in content


def test_tp_metadata_is_preserved_in_result_and_journal(tmp_path: Path):
    engine = make_engine(tmp_path)

    result = handle_webhook(
        payload_now(
            action="sell",
            size_pct=50,
            alert_id="tp1-1",
            reason="take_profit",
            tp_level="tp1",
            strategy_name="elite-breakout-partial-tp",
        ),
        engine,
    )

    assert result["status"] == "rejected"
    assert result["reason"] == "no_position"
    assert result["signal_reason"] == "take_profit"
    assert result["tp_level"] == "tp1"
    assert result["strategy_name"] == "elite-breakout-partial-tp"

    content = (tmp_path / "journal.jsonl").read_text(encoding="utf-8")
    assert '"signal_reason": "take_profit"' in content
    assert '"tp_level": "tp1"' in content
    assert '"strategy_name": "elite-breakout-partial-tp"' in content


def test_sell_records_pnl_in_result_and_journal(tmp_path: Path):
    engine = make_engine(tmp_path)

    handle_webhook(payload_now(action="buy", alert_id="buy-pnl-1"), engine)
    result = handle_webhook(
        payload_now(
            action="sell",
            size_pct=100,
            price=2100,
            alert_id="sell-pnl-1",
            reason="take_profit",
            tp_level="tp2",
            strategy_name="elite-breakout-partial-tp",
        ),
        engine,
    )

    assert result["status"] == "filled"
    assert result["pnl"] == "5.00"
    content = (tmp_path / "journal.jsonl").read_text(encoding="utf-8")
    assert '"pnl": "5.00"' in content


def test_live_mode_defaults_off_and_builds_paper_components(tmp_path: Path):
    config = BotConfig(
        webhook_passphrase="topsecret",
        allowed_symbols=["ETH/USDT"],
        quote_asset="USDT",
        paper_starting_balance=Decimal("1000"),
        journal_path=tmp_path / "journal.jsonl",
        dedup_store_path=tmp_path / "dedup.json",
    )

    engine, market = build_execution_components(config)

    assert config.live_mode is False
    assert isinstance(engine.broker, PaperBroker)
    assert market is None


def test_live_mode_builds_ccxt_adapter_with_factory(tmp_path: Path):
    fake = FakeExchange()
    config = BotConfig(
        webhook_passphrase="topsecret",
        allowed_symbols=["ETH/USDT"],
        quote_asset="USDT",
        paper_starting_balance=Decimal("1000"),
        journal_path=tmp_path / "journal.jsonl",
        dedup_store_path=tmp_path / "dedup.json",
        live_mode=True,
        exchange_api_key="key",
        exchange_api_secret="secret",
    )

    engine, market = build_execution_components(config, exchange_factory=lambda params: fake)

    assert isinstance(engine.broker, PaperBroker)
    assert isinstance(market, CCXTBinanceAdapter)
    assert fake.sandbox_enabled is True
    assert market.fetch_balances()["USDT"] == Decimal("123.45")
    assert market.fetch_last_price("ETH/USDT") == Decimal("2100.12")
