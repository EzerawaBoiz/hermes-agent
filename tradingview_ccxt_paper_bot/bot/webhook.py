from __future__ import annotations

from .engine import TradingEngine
from .models import TradeSignal


def handle_webhook(payload: dict, engine: TradingEngine) -> dict[str, str]:
    try:
        signal = TradeSignal.from_payload(payload)
        return engine.process(signal)
    except ValueError as exc:
        return {"status": "rejected", "reason": str(exc)}
