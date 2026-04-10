from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_DOWN


@dataclass(slots=True)
class PaperBroker:
    starting_balance: Decimal
    quote_asset: str = "USDT"
    _balances: dict[str, Decimal] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._balances = {
            self.quote_asset: Decimal(self.starting_balance),
        }

    def get_balances(self) -> dict[str, Decimal]:
        return {asset: amount for asset, amount in self._balances.items()}

    def position_size(self, base_asset: str) -> Decimal:
        return self._balances.get(base_asset, Decimal("0"))

    def buy(self, symbol: str, price: Decimal, notional: Decimal) -> dict[str, str]:
        base_asset, quote_asset = symbol.split("/")
        if quote_asset != self.quote_asset:
            raise ValueError("unsupported_quote_asset")
        if self._balances.get(self.quote_asset, Decimal("0")) < notional:
            raise ValueError("insufficient_quote_balance")
        base_filled = (notional / price).quantize(Decimal("0.00000001"), rounding=ROUND_DOWN)
        self._balances[self.quote_asset] -= notional
        self._balances[base_asset] = self._balances.get(base_asset, Decimal("0")) + base_filled
        return {
            "status": "filled",
            "side": "buy",
            "symbol": symbol,
            "price": f"{price}",
            "notional": f"{notional}",
            "base_filled": f"{base_filled.normalize()}" if base_filled != 0 else "0",
        }

    def sell(self, symbol: str, price: Decimal, size_pct: Decimal) -> dict[str, str]:
        base_asset, quote_asset = symbol.split("/")
        if quote_asset != self.quote_asset:
            raise ValueError("unsupported_quote_asset")
        current_size = self._balances.get(base_asset, Decimal("0"))
        if current_size <= 0:
            raise ValueError("no_position")
        base_to_sell = (current_size * (size_pct / Decimal("100"))).quantize(
            Decimal("0.00000001"), rounding=ROUND_DOWN
        )
        if base_to_sell <= 0:
            raise ValueError("no_position")
        proceeds = (base_to_sell * price).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        self._balances[base_asset] = current_size - base_to_sell
        self._balances[self.quote_asset] = self._balances.get(self.quote_asset, Decimal("0")) + proceeds
        return {
            "status": "filled",
            "side": "sell",
            "symbol": symbol,
            "price": f"{price}",
            "base_filled": f"{base_to_sell.normalize()}" if base_to_sell != 0 else "0",
            "quote_received": f"{proceeds}",
        }
