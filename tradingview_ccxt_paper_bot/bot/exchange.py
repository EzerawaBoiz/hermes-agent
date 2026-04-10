from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Callable

from .config import BotConfig
from .dedup import AlertDeduplicator
from .engine import TradingEngine
from .journal import JsonlJournal
from .paper_broker import PaperBroker


def _precision_to_step(value: Any) -> Decimal | None:
    if value is None:
        return None
    precision = int(value)
    if precision < 0:
        return None
    return Decimal("1").scaleb(-precision)


def _to_decimal(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    return Decimal(str(value))


def _is_step_aligned(value: Decimal, step: Decimal | None) -> bool:
    if step is None or step <= 0:
        return True
    units = value / step
    return units == units.to_integral_value()


@dataclass(frozen=True, slots=True)
class ExchangeSymbolRules:
    min_notional: Decimal | None = None
    amount_step: Decimal | None = None
    price_step: Decimal | None = None


@dataclass(slots=True)
class CCXTBinanceAdapter:
    exchange: Any
    _rules_cache: dict[str, ExchangeSymbolRules] | None = None

    def fetch_balances(self) -> dict[str, Decimal]:
        raw = self.exchange.fetch_balance()
        free = raw.get("free", {})
        return {asset: Decimal(str(amount)) for asset, amount in free.items()}

    def fetch_last_price(self, symbol: str) -> Decimal:
        raw = self.exchange.fetch_ticker(symbol)
        return Decimal(str(raw["last"]))

    def fetch_symbol_rules(self, symbol: str) -> ExchangeSymbolRules:
        if self._rules_cache is None:
            self._rules_cache = {}
        cached = self._rules_cache.get(symbol)
        if cached is not None:
            return cached
        if hasattr(self.exchange, "load_markets"):
            markets = self.exchange.load_markets()
            market = markets[symbol]
        elif hasattr(self.exchange, "market"):
            market = self.exchange.market(symbol)
        else:
            raise ValueError("exchange_markets_unavailable")
        limits = market.get("limits", {})
        precision = market.get("precision", {})
        rules = ExchangeSymbolRules(
            min_notional=_to_decimal(limits.get("cost", {}).get("min")),
            amount_step=_precision_to_step(precision.get("amount")),
            price_step=_precision_to_step(precision.get("price")),
        )
        self._rules_cache[symbol] = rules
        return rules

    def validate_buy_order(self, symbol: str, price: Decimal, notional: Decimal) -> str | None:
        rules = self.fetch_symbol_rules(symbol)
        if rules.min_notional is not None and notional < rules.min_notional:
            return "exchange_min_notional"
        if not _is_step_aligned(price, rules.price_step):
            return "exchange_price_precision"
        base_amount = notional / price
        if not _is_step_aligned(base_amount, rules.amount_step):
            return "exchange_amount_precision"
        return None

    def validate_sell_order(self, symbol: str, price: Decimal, base_amount: Decimal, quote_amount: Decimal) -> str | None:
        rules = self.fetch_symbol_rules(symbol)
        if rules.min_notional is not None and quote_amount < rules.min_notional:
            return "exchange_min_notional"
        if not _is_step_aligned(price, rules.price_step):
            return "exchange_price_precision"
        if not _is_step_aligned(base_amount, rules.amount_step):
            return "exchange_amount_precision"
        return None

    def place_market_order(
        self,
        symbol: str,
        side: str,
        amount: Decimal | str,
        *,
        live_mode: bool,
        allow_live_orders: bool,
        confirm_live: bool,
    ) -> dict[str, Any]:
        if not live_mode:
            raise ValueError("live_mode_disabled")
        if not allow_live_orders:
            raise ValueError("live_orders_not_enabled")
        if not confirm_live:
            raise ValueError("live_order_not_confirmed")
        return self.exchange.create_order(symbol, "market", side, float(Decimal(str(amount))))


def _default_exchange_factory(params: dict[str, Any]):
    import ccxt  # type: ignore

    return ccxt.binance(params)


def build_execution_components(
    config: BotConfig,
    exchange_factory: Callable[[dict[str, Any]], Any] | None = None,
) -> tuple[TradingEngine, CCXTBinanceAdapter | None]:
    broker = PaperBroker(starting_balance=config.paper_starting_balance, quote_asset=config.quote_asset)
    journal = JsonlJournal(config.journal_path)
    dedup = AlertDeduplicator(config.dedup_store_path)

    market: CCXTBinanceAdapter | None = None
    if config.live_mode:
        params = {
            "apiKey": config.exchange_api_key,
            "secret": config.exchange_api_secret,
            "enableRateLimit": True,
        }
        factory = exchange_factory or _default_exchange_factory
        exchange = factory(params)
        if hasattr(exchange, "set_sandbox_mode"):
            exchange.set_sandbox_mode(True)
        market = CCXTBinanceAdapter(exchange)

    engine = TradingEngine(config=config, broker=broker, journal=journal, deduplicator=dedup, market_adapter=market)
    return engine, market
