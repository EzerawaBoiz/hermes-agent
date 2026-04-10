from __future__ import annotations

from tradingview_ccxt_paper_bot.bot.exchange import CCXTBinanceAdapter


class FakeOrderExchange:
    def __init__(self):
        self.calls = []

    def create_order(self, symbol: str, order_type: str, side: str, amount: float):
        self.calls.append((symbol, order_type, side, amount))
        return {"id": "order-123", "symbol": symbol, "type": order_type, "side": side, "amount": amount}


def test_place_market_order_rejects_when_live_mode_disabled():
    exchange = FakeOrderExchange()
    adapter = CCXTBinanceAdapter(exchange)

    try:
        adapter.place_market_order("ETH/USDT", "buy", "0.01", live_mode=False, allow_live_orders=False, confirm_live=False)
    except ValueError as exc:
        assert str(exc) == "live_mode_disabled"
    else:
        raise AssertionError("expected live_mode_disabled")

    assert exchange.calls == []


def test_place_market_order_rejects_when_live_orders_not_enabled():
    exchange = FakeOrderExchange()
    adapter = CCXTBinanceAdapter(exchange)

    try:
        adapter.place_market_order("ETH/USDT", "buy", "0.01", live_mode=True, allow_live_orders=False, confirm_live=True)
    except ValueError as exc:
        assert str(exc) == "live_orders_not_enabled"
    else:
        raise AssertionError("expected live_orders_not_enabled")

    assert exchange.calls == []


def test_place_market_order_rejects_without_explicit_confirmation():
    exchange = FakeOrderExchange()
    adapter = CCXTBinanceAdapter(exchange)

    try:
        adapter.place_market_order("ETH/USDT", "buy", "0.01", live_mode=True, allow_live_orders=True, confirm_live=False)
    except ValueError as exc:
        assert str(exc) == "live_order_not_confirmed"
    else:
        raise AssertionError("expected live_order_not_confirmed")

    assert exchange.calls == []


def test_place_market_order_submits_only_when_all_guards_pass():
    exchange = FakeOrderExchange()
    adapter = CCXTBinanceAdapter(exchange)

    result = adapter.place_market_order("ETH/USDT", "sell", "0.25", live_mode=True, allow_live_orders=True, confirm_live=True)

    assert exchange.calls == [("ETH/USDT", "market", "sell", 0.25)]
    assert result["id"] == "order-123"
