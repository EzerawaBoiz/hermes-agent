from __future__ import annotations

from pathlib import Path

from tradingview_ccxt_paper_bot.bot.config import BotConfig


def test_bot_config_from_yaml_loads_sibling_dotenv_credentials(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("EXCHANGE_API_KEY", raising=False)
    monkeypatch.delenv("EXCHANGE_API_SECRET", raising=False)
    monkeypatch.delenv("BINANCE_API_KEY", raising=False)
    monkeypatch.delenv("BINANCE_API_SECRET", raising=False)
    config_path = tmp_path / "config.yaml"
    config_path.write_text("webhook_passphrase: topsecret\nlive_mode: true\n", encoding="utf-8")
    (tmp_path / ".env").write_text(
        "BINANCE_API_KEY=dotenv-key\nBINANCE_API_SECRET=dotenv-secret\n",
        encoding="utf-8",
    )

    config = BotConfig.from_yaml(config_path)

    assert config.exchange_api_key == "dotenv-key"
    assert config.exchange_api_secret == "dotenv-secret"


def test_dotenv_does_not_override_real_environment(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("BINANCE_API_KEY", "env-key")
    monkeypatch.setenv("BINANCE_API_SECRET", "env-secret")
    config_path = tmp_path / "config.yaml"
    config_path.write_text("webhook_passphrase: topsecret\nlive_mode: true\n", encoding="utf-8")
    (tmp_path / ".env").write_text(
        "BINANCE_API_KEY=dotenv-key\nBINANCE_API_SECRET=dotenv-secret\n",
        encoding="utf-8",
    )

    config = BotConfig.from_yaml(config_path)

    assert config.exchange_api_key == "env-key"
    assert config.exchange_api_secret == "env-secret"
