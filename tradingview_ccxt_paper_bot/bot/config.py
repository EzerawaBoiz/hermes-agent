from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml


def _load_dotenv_if_present(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or key in os.environ:
            continue
        os.environ[key] = value.strip().strip('"').strip("'")


@dataclass(slots=True)
class RiskConfig:
    max_notional_per_trade: Decimal = Decimal("100")
    max_daily_loss: Decimal = Decimal("50")
    cooldown_minutes: int = 5
    circuit_breaker_max_consecutive_losses: int = 3


@dataclass(slots=True)
class BotConfig:
    webhook_passphrase: str
    allowed_symbols: list[str] = field(default_factory=lambda: ["ETH/USDT"])
    quote_asset: str = "USDT"
    paper_starting_balance: Decimal = Decimal("1000")
    live_mode: bool = False
    allow_live_orders: bool = False
    kill_switch_enabled: bool = False
    exchange_api_key: str = ""
    exchange_api_secret: str = ""
    auth_window_seconds: int = 90
    journal_path: Path = Path("journal.jsonl")
    dedup_store_path: Path = Path("dedup.json")
    risk: RiskConfig = field(default_factory=RiskConfig)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "BotConfig":
        path = Path(path)
        _load_dotenv_if_present(path.with_name(".env"))
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        risk_raw: dict[str, Any] = raw.get("risk", {})
        risk = RiskConfig(
            max_notional_per_trade=Decimal(str(risk_raw.get("max_notional_per_trade", "100"))),
            max_daily_loss=Decimal(str(risk_raw.get("max_daily_loss", "50"))),
            cooldown_minutes=int(risk_raw.get("cooldown_minutes", 5)),
            circuit_breaker_max_consecutive_losses=int(
                risk_raw.get("circuit_breaker_max_consecutive_losses", 3)
            ),
        )

        exchange_api_key = str(
            raw.get("exchange_api_key")
            or os.getenv("EXCHANGE_API_KEY")
            or os.getenv("BINANCE_API_KEY")
            or ""
        )
        exchange_api_secret = str(
            raw.get("exchange_api_secret")
            or os.getenv("EXCHANGE_API_SECRET")
            or os.getenv("BINANCE_API_SECRET")
            or ""
        )

        return cls(
            webhook_passphrase=str(raw.get("webhook_passphrase", "")),
            allowed_symbols=list(raw.get("allowed_symbols", ["ETH/USDT"])),
            quote_asset=str(raw.get("quote_asset", "USDT")),
            paper_starting_balance=Decimal(str(raw.get("paper_starting_balance", "1000"))),
            live_mode=bool(raw.get("live_mode", False)),
            allow_live_orders=bool(raw.get("allow_live_orders", False)),
            kill_switch_enabled=bool(raw.get("kill_switch_enabled", False)),
            exchange_api_key=exchange_api_key,
            exchange_api_secret=exchange_api_secret,
            auth_window_seconds=int(raw.get("auth_window_seconds", 90)),
            journal_path=Path(raw.get("journal_path", "journal.jsonl")),
            dedup_store_path=Path(raw.get("dedup_store_path", "dedup.json")),
            risk=risk,
        )
