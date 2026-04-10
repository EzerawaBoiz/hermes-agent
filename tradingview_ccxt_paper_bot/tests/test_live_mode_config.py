from __future__ import annotations

from tradingview_ccxt_paper_bot.bot.config import BotConfig


def test_allow_live_orders_defaults_false():
    config = BotConfig(webhook_passphrase="topsecret")

    assert config.live_mode is False
    assert config.allow_live_orders is False
