from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN
from typing import Any


def _to_decimal(value: Any, default: str = "0") -> Decimal:
    if value is None:
        return Decimal(default)
    return Decimal(str(value))


def _to_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        dt = value
    elif value is None or str(value).strip() == "":
        dt = datetime.now(timezone.utc)
    else:
        text = str(value).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass(slots=True)
class TradeSignal:
    action: str
    symbol: str
    price: Decimal
    timeframe: str = ""
    source: str = "tradingview"
    passphrase: str = ""
    notional_usdt: Decimal = Decimal("0")
    size_pct: Decimal = Decimal("100")
    alert_id: str = ""
    signal_reason: str = ""
    tp_level: str = ""
    strategy_name: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw_payload: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "TradeSignal":
        return cls(
            action=str(payload.get("action", "")).strip().lower(),
            symbol=str(payload.get("symbol", "")).strip().upper(),
            price=_to_decimal(payload.get("price")),
            timeframe=str(payload.get("timeframe", "")).strip(),
            source=str(payload.get("source", "tradingview")).strip(),
            passphrase=str(payload.get("passphrase", "")),
            notional_usdt=_to_decimal(payload.get("notional_usdt")),
            size_pct=_to_decimal(payload.get("size_pct"), "100"),
            alert_id=str(payload.get("alert_id", "")).strip(),
            signal_reason=str(payload.get("reason", "")).strip(),
            tp_level=str(payload.get("tp_level", "")).strip(),
            strategy_name=str(payload.get("strategy_name", "")).strip(),
            timestamp=_to_datetime(payload.get("timestamp")),
            raw_payload=dict(payload),
        )

    def validate(self) -> None:
        if self.action not in {"buy", "sell"}:
            raise ValueError("unsupported_action")
        if not self.symbol or "/" not in self.symbol:
            raise ValueError("invalid_symbol")
        if self.price <= 0:
            raise ValueError("invalid_price")
        if self.action == "buy" and self.notional_usdt <= 0:
            raise ValueError("missing_notional")
        if self.action == "sell" and (self.size_pct <= 0 or self.size_pct > 100):
            raise ValueError("invalid_size_pct")

    def rounded_base_size(self) -> Decimal:
        if self.price <= 0 or self.notional_usdt <= 0:
            return Decimal("0")
        return (self.notional_usdt / self.price).quantize(Decimal("0.00000001"), rounding=ROUND_DOWN)
