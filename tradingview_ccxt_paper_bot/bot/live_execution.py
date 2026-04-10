from __future__ import annotations

from decimal import Decimal, ROUND_DOWN
from typing import Any

from .config import BotConfig


def _quantize_base_amount(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.00000001"), rounding=ROUND_DOWN)


def _try_fetch_rules(adapter: Any, symbol: str) -> Any | None:
    if not hasattr(adapter, "fetch_symbol_rules"):
        return None
    try:
        return adapter.fetch_symbol_rules(symbol)
    except Exception:
        return None


def _normalized_preview_price(adapter: Any, symbol: str, price: Decimal) -> Decimal:
    rules = _try_fetch_rules(adapter, symbol)
    if rules is None:
        return price
    price_step = getattr(rules, "price_step", None)
    if not price_step:
        return price
    return price.quantize(price_step, rounding=ROUND_DOWN)


def _normalized_preview_amount(adapter: Any, symbol: str, amount: Decimal) -> Decimal:
    rules = _try_fetch_rules(adapter, symbol)
    amount_step = getattr(rules, "amount_step", None) if rules is not None else None
    if not amount_step:
        return _quantize_base_amount(amount)
    return amount.quantize(amount_step, rounding=ROUND_DOWN)


def build_live_order_preview(
    config: BotConfig,
    adapter: Any,
    *,
    symbol: str,
    side: str,
    notional_usdt: Decimal | None = None,
    base_amount: Decimal | None = None,
) -> dict[str, str]:
    symbol = symbol.upper()
    side = side.lower()
    if symbol not in config.allowed_symbols:
        raise ValueError("symbol_not_allowed")
    if config.kill_switch_enabled:
        raise ValueError("kill_switch_active")
    if side not in {"buy", "sell"}:
        raise ValueError("unsupported_side")

    last_price = _normalized_preview_price(adapter, symbol, adapter.fetch_last_price(symbol))
    if side == "buy":
        if notional_usdt is None or notional_usdt <= 0:
            raise ValueError("missing_notional")
        resolved_base_amount = _normalized_preview_amount(adapter, symbol, notional_usdt / last_price)
        estimated_notional = (resolved_base_amount * last_price).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        rules = _try_fetch_rules(adapter, symbol)
        if rules is not None:
            min_notional = getattr(rules, "min_notional", None)
            if min_notional is not None and estimated_notional < min_notional:
                raise ValueError("exchange_min_notional")
        return {
            "status": "preview",
            "symbol": symbol,
            "side": side,
            "last_price": str(last_price),
            "notional_usdt": str(estimated_notional),
            "base_amount": str(resolved_base_amount.normalize()),
        }

    if base_amount is None or base_amount <= 0:
        raise ValueError("missing_base_amount")
    quote_amount = (base_amount * last_price).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    validation_error = adapter.validate_sell_order(symbol, last_price, base_amount, quote_amount)
    if validation_error:
        raise ValueError(validation_error)
    return {
        "status": "preview",
        "symbol": symbol,
        "side": side,
        "last_price": str(last_price),
        "base_amount": str(base_amount.normalize()),
        "quote_amount": str(quote_amount),
    }


def execute_live_market_order(
    config: BotConfig,
    adapter: Any,
    *,
    symbol: str,
    side: str,
    base_amount: Decimal,
    confirm_live: bool,
) -> dict[str, Any]:
    order = adapter.place_market_order(
        symbol,
        side,
        base_amount,
        live_mode=config.live_mode,
        allow_live_orders=config.allow_live_orders,
        confirm_live=confirm_live,
    )
    return {"status": "submitted", "order": order}
