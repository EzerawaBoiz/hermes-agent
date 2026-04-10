# TradingView -> CCXT Binance Spot Paper Bot

Safe starter scaffold for:
- TradingView alerts
- webhook receiver
- risk validation
- Binance spot paper execution model
- future CCXT live adapter extension

## Current v1

This scaffold is intentionally paper-only by default.

Included:
- runnable stdlib HTTP webhook server
- webhook payload parsing
- constant-time passphrase validation
- timestamp freshness window for alerts
- alert_id deduplication
- JSONL journal/log storage
- optional TP/strategy metadata in webhook payloads and journal output
- realized sell PnL recorded in journal entries
- allowed symbol whitelist
- max notional per trade guard
- paper broker balances
- spot buy/sell flow
- cooldown hook after loss / loss-limit event
- optional CCXT Binance market/account adapter path
- unit tests

Not included yet:
- real Binance order execution
- persistent database
- dashboard
- TradingView-hosted webhook server deployment
- multi-alert strategy logic beyond incoming signals
- live order placement is still intentionally off by default in the webhook flow

A guarded CCXT live-order wrapper now exists in `bot/exchange.py` as `CCXTBinanceAdapter.place_market_order()`. It refuses to submit unless all three conditions are true:
- `live_mode=True`
- `allow_live_orders=True`
- an explicit confirmation flag is provided at call time

Additional safety switches now supported in config:
- `kill_switch_enabled: true` immediately rejects all trades
- `risk.circuit_breaker_max_consecutive_losses` trips a breaker after N losing exits and rejects subsequent trades with `circuit_breaker_active`

## Folder layout

- `bot/config.py` - config objects + YAML loader
- `bot/models.py` - signal model/validation
- `bot/paper_broker.py` - paper spot execution simulator
- `bot/journal.py` - JSONL trade/event journal
- `bot/summary.py` - journal PnL summary grouped by exit type
- `bot/dedup.py` - alert ID dedup storage
- `bot/exchange.py` - CCXT Binance adapter + component builder
- `bot/engine.py` - validation + execution orchestrator
- `bot/webhook.py` - webhook handler entrypoint
- `bot/server.py` - runnable HTTP webhook server
- `tests/test_bot.py` - core v1 test coverage
- `tests/test_v2.py` - v2 hardening/dedup/journal/adapter coverage

## Expected TradingView alert JSON

```json
{
  "passphrase": "topsecret",
  "action": "buy",
  "symbol": "ETH/USDT",
  "price": 2000,
  "notional_usdt": 100,
  "timeframe": "1m",
  "source": "tradingview"
}
```

Sell example:

```json
{
  "passphrase": "topsecret",
  "action": "sell",
  "symbol": "ETH/USDT",
  "price": 2500,
  "size_pct": 100,
  "timeframe": "5m"
}
```

Optional metadata for cleaner journaling:

```json
{
  "passphrase": "topsecret",
  "action": "sell",
  "symbol": "ETH/USDT",
  "price": 2500,
  "size_pct": 50,
  "timeframe": "5m",
  "alert_id": "elite-tp1-123",
  "timestamp": "2026-04-10T02:21:06+00:00",
  "reason": "take_profit",
  "tp_level": "tp1",
  "strategy_name": "elite-breakout-partial-tp"
}
```

Recommended TradingView alert payloads for `hermes_eth_mtf_elite_breakout_strategy_partial_tp.pine`:

Buy (`Hermes Elite Breakout Buy`):
```json
{
  "passphrase": "topsecret",
  "action": "buy",
  "symbol": "ETH/USDT",
  "price": {{close}},
  "notional_usdt": 100,
  "timeframe": "{{interval}}",
  "alert_id": "elite-buy-{{time}}",
  "timestamp": "{{time}}",
  "source": "tradingview",
  "reason": "entry",
  "tp_level": "entry",
  "strategy_name": "elite-breakout-partial-tp"
}
```

TP1 (`Hermes Elite TP1`):
```json
{
  "passphrase": "topsecret",
  "action": "sell",
  "symbol": "ETH/USDT",
  "price": {{close}},
  "size_pct": 50,
  "timeframe": "{{interval}}",
  "alert_id": "elite-tp1-{{time}}",
  "timestamp": "{{time}}",
  "source": "tradingview",
  "reason": "take_profit",
  "tp_level": "tp1",
  "strategy_name": "elite-breakout-partial-tp"
}
```

TP2 (`Hermes Elite TP2`):
```json
{
  "passphrase": "topsecret",
  "action": "sell",
  "symbol": "ETH/USDT",
  "price": {{close}},
  "size_pct": 100,
  "timeframe": "{{interval}}",
  "alert_id": "elite-tp2-{{time}}",
  "timestamp": "{{time}}",
  "source": "tradingview",
  "reason": "take_profit",
  "tp_level": "tp2",
  "strategy_name": "elite-breakout-partial-tp"
}
```

Stop loss (`Hermes Elite Stop Loss`):
```json
{
  "passphrase": "topsecret",
  "action": "sell",
  "symbol": "ETH/USDT",
  "price": {{close}},
  "size_pct": 100,
  "timeframe": "{{interval}}",
  "alert_id": "elite-sl-{{time}}",
  "timestamp": "{{time}}",
  "source": "tradingview",
  "reason": "stop_loss",
  "tp_level": "stop",
  "strategy_name": "elite-breakout-partial-tp"
}
```

Trend exit (`Hermes Elite Trend Exit`):
```json
{
  "passphrase": "topsecret",
  "action": "sell",
  "symbol": "ETH/USDT",
  "price": {{close}},
  "size_pct": 100,
  "timeframe": "{{interval}}",
  "alert_id": "elite-trend-exit-{{time}}",
  "timestamp": "{{time}}",
  "source": "tradingview",
  "reason": "trend_exit",
  "tp_level": "final",
  "strategy_name": "elite-breakout-partial-tp"
}
```

## Run it

```bash
cd tradingview_ccxt_paper_bot
python -m bot.server --config config.example.yaml --host 127.0.0.1 --port 8008
```

Public CCXT market-data smoke check:

```bash
cd tradingview_ccxt_paper_bot
PYTHONPATH=.. ../venv/bin/python scripts/ccxt_public_smoke.py --symbol ETH/USDT
PYTHONPATH=.. ../venv/bin/python scripts/ccxt_public_smoke.py --symbol ETH/USDT --sandbox
```

Authenticated CCXT balance smoke check:

```bash
cd tradingview_ccxt_paper_bot
export BINANCE_API_KEY=***
export BINANCE_API_SECRET=***
PYTHONPATH=.. ../venv/bin/python scripts/ccxt_public_smoke.py --balances --sandbox
```

Explicit live-order preview helper:

```bash
cd tradingview_ccxt_paper_bot
PYTHONPATH=.. ../venv/bin/python scripts/live_order_smoke.py \
  --config config.example.yaml \
  --symbol ETH/USDT \
  --side buy \
  --notional-usdt 3000 \
  --sandbox
```

The live-order helper is separate from the webhook flow. It only submits if you pass `--execute --confirm-live` and your config enables both `live_mode: true` and `allow_live_orders: true`.

Optional local `.env` support:

```bash
cd tradingview_ccxt_paper_bot
cat > .env <<'EOF'
BINANCE_API_KEY=your_key
BINANCE_API_SECRET=your_secret
EOF
```

The script also accepts `EXCHANGE_API_KEY` / `EXCHANGE_API_SECRET`, and `config.example.yaml` loading will fall back in this order when YAML credentials are omitted:
- explicit process env
- sibling `.env`
- `BINANCE_API_KEY` / `BINANCE_API_SECRET`

Journal PnL summary:

```bash
cd tradingview_ccxt_paper_bot
python -m bot.report --journal journal.jsonl
```

Webhook endpoint:
- `POST /webhook`

Health check:
- `GET /health`

## Risk notes

Use paper mode first.
Before live trading, add at least:
- duplicate alert protection
- stop-loss / take-profit logic
- persistent trade journal
- exchange min-notional validation
- real CCXT Binance adapter
- secrets via environment variables
- kill switch

## Next recommended build steps

1. add an HTTP webhook server
2. add config.yaml + .env loading
3. add CCXT Binance adapter for account/market info
4. add trade journal persistence
5. add signal idempotency
6. add stop-loss/take-profit automation
7. only then add live mode
