from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal, ROUND_DOWN
import hmac

from .config import BotConfig
from .dedup import AlertDeduplicator
from .journal import JsonlJournal
from .models import TradeSignal
from .paper_broker import PaperBroker


@dataclass(slots=True)
class TradingEngine:
    config: BotConfig
    broker: PaperBroker
    journal: JsonlJournal | None = None
    deduplicator: AlertDeduplicator | None = None
    market_adapter: object | None = None
    realized_pnl_today: Decimal = Decimal("0")
    cooldown_until: datetime | None = None
    consecutive_loss_count: int = 0
    circuit_breaker_tripped: bool = False
    entry_notionals: dict[str, Decimal] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.deduplicator is None:
            self.deduplicator = AlertDeduplicator(self.config.dedup_store_path)

    def process(self, signal: TradeSignal) -> dict[str, str]:
        result = self._with_signal_metadata(signal, self._process_inner(signal))
        if self.journal is not None:
            self.journal.write(
                {
                    "alert_id": signal.alert_id,
                    "action": signal.action,
                    "symbol": signal.symbol,
                    "timeframe": signal.timeframe,
                    "timestamp": signal.timestamp.isoformat(),
                    **result,
                }
            )
        return result

    def _with_signal_metadata(self, signal: TradeSignal, result: dict[str, str]) -> dict[str, str]:
        enriched = dict(result)
        if signal.signal_reason:
            enriched["signal_reason"] = signal.signal_reason
        if signal.tp_level:
            enriched["tp_level"] = signal.tp_level
        if signal.strategy_name:
            enriched["strategy_name"] = signal.strategy_name
        return enriched

    def _process_inner(self, signal: TradeSignal) -> dict[str, str]:
        if not self.config.webhook_passphrase or not hmac.compare_digest(signal.passphrase, self.config.webhook_passphrase):
            return {"status": "rejected", "reason": "invalid_passphrase"}

        signal.validate()

        age_seconds = abs((datetime.now(UTC) - signal.timestamp).total_seconds())
        if age_seconds > self.config.auth_window_seconds:
            return {"status": "rejected", "reason": "stale_timestamp"}
        if self.deduplicator and not self.deduplicator.check_and_mark(signal.alert_id):
            return {"status": "rejected", "reason": "duplicate_alert"}
        if self.config.kill_switch_enabled:
            return {"status": "rejected", "reason": "kill_switch_active"}
        if self.circuit_breaker_tripped:
            return {"status": "rejected", "reason": "circuit_breaker_active"}
        if signal.symbol not in self.config.allowed_symbols:
            return {"status": "rejected", "reason": "symbol_not_allowed"}
        if self.cooldown_until and datetime.now(UTC) < self.cooldown_until:
            return {"status": "rejected", "reason": "cooldown_active"}

        if signal.action == "buy":
            return self._handle_buy(signal)
        return self._handle_sell(signal)

    def _handle_buy(self, signal: TradeSignal) -> dict[str, str]:
        if signal.notional_usdt > self.config.risk.max_notional_per_trade:
            return {"status": "rejected", "reason": "max_notional_exceeded"}
        if self.market_adapter is not None:
            reason = self.market_adapter.validate_buy_order(signal.symbol, signal.price, signal.notional_usdt)
            if reason:
                return {"status": "rejected", "reason": reason}
        result = self.broker.buy(signal.symbol, signal.price, signal.notional_usdt)
        self.entry_notionals[signal.symbol] = signal.notional_usdt
        return result

    def _handle_sell(self, signal: TradeSignal) -> dict[str, str]:
        base_asset = signal.symbol.split("/")[0]
        current_size = self.broker.position_size(base_asset)
        if current_size <= 0:
            return {"status": "rejected", "reason": "no_position"}
        base_to_sell = (current_size * (signal.size_pct / Decimal("100"))).quantize(
            Decimal("0.00000001"), rounding=ROUND_DOWN
        )
        quote_amount = (base_to_sell * signal.price).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        if self.market_adapter is not None:
            reason = self.market_adapter.validate_sell_order(signal.symbol, signal.price, base_to_sell, quote_amount)
            if reason:
                return {"status": "rejected", "reason": reason}
        result = self.broker.sell(signal.symbol, signal.price, signal.size_pct)
        entry_notional = self.entry_notionals.get(signal.symbol, Decimal("0"))
        exit_notional = Decimal(result["quote_received"])
        pnl = exit_notional - entry_notional
        self.realized_pnl_today += pnl
        result["pnl"] = f"{pnl.quantize(Decimal('0.01'))}"
        if pnl < 0:
            self.consecutive_loss_count += 1
        else:
            self.consecutive_loss_count = 0
        if self.consecutive_loss_count >= self.config.risk.circuit_breaker_max_consecutive_losses:
            self.circuit_breaker_tripped = True
        if pnl < 0 or abs(self.realized_pnl_today) >= self.config.risk.max_daily_loss:
            self.cooldown_until = datetime.now(UTC) + timedelta(minutes=self.config.risk.cooldown_minutes)
        if self.broker.position_size(base_asset) <= 0:
            self.entry_notionals.pop(signal.symbol, None)
        return result
