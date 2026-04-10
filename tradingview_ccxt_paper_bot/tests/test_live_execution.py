from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from tradingview_ccxt_paper_bot.bot.config import BotConfig
from tradingview_ccxt_paper_bot.bot.live_execution import build_live_order_preview, execute_live_market_order


class FakeExchange:
    def __init__(self):
        self.orders = []

    def create_order(self, symbol: str, order_type: str, side: str, amount: float):
        self.orders.append((symbol, order_type, side, amount))
        return {"id": "live-1", "symbol": symbol, "type": order_type, "side": side, "amount": amount}


class FakeAdapter:
    def __init__(self):
        self.last_price_calls = []
        self.place_calls = []

    def fetch_last_price(self, symbol: str) -> Decimal:
        self.last_price_calls.append(symbol)
        return Decimal("2000")

    def validate_sell_order(self, symbol: str, price: Decimal, base_amount: Decimal, quote_amount: Decimal):
        return None

    def validate_buy_order(self, symbol: str, price: Decimal, notional: Decimal):
        return None

    def place_market_order(self, symbol: str, side: str, amount: Decimal | str, *, live_mode: bool, allow_live_orders: bool, confirm_live: bool):
        self.place_calls.append((symbol, side, Decimal(str(amount)), live_mode, allow_live_orders, confirm_live))
        return {"id": "live-2", "symbol": symbol, "side": side, "amount": str(amount)}


def make_config(tmp_path: Path, **overrides) -> BotConfig:
    params = {
        "webhook_passphrase": "topsecret",
        "allowed_symbols": ["ETH/USDT"],
        "quote_asset": "USDT",
        "paper_starting_balance": Decimal("1000"),
        "journal_path": tmp_path / "journal.jsonl",
        "dedup_store_path": tmp_path / "dedup.json",
        "live_mode": True,
        "allow_live_orders": True,
    }
    params.update(overrides)
    return BotConfig(**params)


def test_build_live_order_preview_for_buy_uses_market_price_and_notional(tmp_path: Path):
    config = make_config(tmp_path)
    adapter = FakeAdapter()

    preview = build_live_order_preview(config, adapter, symbol="ETH/USDT", side="buy", notional_usdt=Decimal("100"))

    assert preview["status"] == "preview"
    assert preview["symbol"] == "ETH/USDT"
    assert preview["side"] == "buy"
    assert preview["last_price"] == "2000"
    assert preview["base_amount"] == "0.05"


def test_build_live_order_preview_rejects_symbol_not_allowed(tmp_path: Path):
    config = make_config(tmp_path, allowed_symbols=["BTC/USDT"])
    adapter = FakeAdapter()

    try:
        build_live_order_preview(config, adapter, symbol="ETH/USDT", side="buy", notional_usdt=Decimal("100"))
    except ValueError as exc:
        assert str(exc) == "symbol_not_allowed"
    else:
        raise AssertionError("expected symbol_not_allowed")


def test_execute_live_market_order_uses_adapter_guardrails(tmp_path: Path):
    config = make_config(tmp_path)
    adapter = FakeAdapter()

    result = execute_live_market_order(
        config,
        adapter,
        symbol="ETH/USDT",
        side="sell",
        base_amount=Decimal("0.25"),
        confirm_live=True,
    )

    assert adapter.place_calls == [("ETH/USDT", "sell", Decimal("0.25"), True, True, True)]
    assert result["status"] == "submitted"
    assert result["order"]["id"] == "live-2"
