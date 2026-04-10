from __future__ import annotations

from pathlib import Path

from tradingview_ccxt_paper_bot.bot.config import BotConfig
from tradingview_ccxt_paper_bot.scripts.ccxt_public_smoke import get_exchange_credentials, fetch_balance_summary


class FakeExchange:
    def __init__(self):
        self.sandbox_enabled = False

    def set_sandbox_mode(self, enabled: bool):
        self.sandbox_enabled = enabled

    def fetch_balance(self):
        return {"free": {"USDT": 321.5, "ETH": 0.25}}


def test_bot_config_from_yaml_uses_env_credentials_when_yaml_omits_them(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("EXCHANGE_API_KEY", "env-key")
    monkeypatch.setenv("EXCHANGE_API_SECRET", "env-secret")
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "webhook_passphrase: topsecret\n"
        "live_mode: true\n",
        encoding="utf-8",
    )

    config = BotConfig.from_yaml(config_path)

    assert config.exchange_api_key == "env-key"
    assert config.exchange_api_secret == "env-secret"


def test_bot_config_from_yaml_prefers_yaml_credentials_over_env(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("EXCHANGE_API_KEY", "env-key")
    monkeypatch.setenv("EXCHANGE_API_SECRET", "env-secret")
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "webhook_passphrase: topsecret\n"
        "live_mode: true\n"
        "exchange_api_key: yaml-key\n"
        "exchange_api_secret: yaml-secret\n",
        encoding="utf-8",
    )

    config = BotConfig.from_yaml(config_path)

    assert config.exchange_api_key == "yaml-key"
    assert config.exchange_api_secret == "yaml-secret"


def test_get_exchange_credentials_falls_back_to_binance_env(monkeypatch):
    monkeypatch.delenv("EXCHANGE_API_KEY", raising=False)
    monkeypatch.delenv("EXCHANGE_API_SECRET", raising=False)
    monkeypatch.setenv("BINANCE_API_KEY", "binance-key")
    monkeypatch.setenv("BINANCE_API_SECRET", "binance-secret")

    api_key, api_secret = get_exchange_credentials(None, None)

    assert api_key == "binance-key"
    assert api_secret == "binance-secret"


def test_fetch_balance_summary_uses_adapter_and_marks_sandbox():
    summary = fetch_balance_summary(
        sandbox=True,
        api_key="key",
        api_secret="secret",
        exchange_factory=lambda params: FakeExchange(),
    )

    assert summary == {
        "exchange": "binance",
        "sandbox": True,
        "balances": {"ETH": "0.25", "USDT": "321.5"},
    }
