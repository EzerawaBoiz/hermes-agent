from __future__ import annotations

import json
from pathlib import Path

from tradingview_ccxt_paper_bot.bot.summary import summarize_journal


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def test_summarize_journal_groups_by_reason_and_tp_level(tmp_path: Path):
    journal = tmp_path / "journal.jsonl"
    write_jsonl(
        journal,
        [
            {"status": "filled", "action": "sell", "signal_reason": "take_profit", "tp_level": "tp1", "pnl": "2.50"},
            {"status": "filled", "action": "sell", "signal_reason": "take_profit", "tp_level": "tp2", "pnl": "5.00"},
            {"status": "filled", "action": "sell", "signal_reason": "stop_loss", "tp_level": "stop", "pnl": "-3.00"},
            {"status": "rejected", "action": "sell", "signal_reason": "trend_exit", "tp_level": "final"},
        ],
    )

    summary = summarize_journal(journal)

    assert summary["totals"]["filled_sell_count"] == 3
    assert summary["totals"]["realized_pnl"] == "4.50"
    assert summary["by_exit"]["take_profit:tp1"]["count"] == 1
    assert summary["by_exit"]["take_profit:tp1"]["pnl"] == "2.50"
    assert summary["by_exit"]["take_profit:tp2"]["pnl"] == "5.00"
    assert summary["by_exit"]["stop_loss:stop"]["pnl"] == "-3.00"


def test_summarize_journal_handles_missing_file(tmp_path: Path):
    summary = summarize_journal(tmp_path / "missing.jsonl")

    assert summary["totals"]["filled_sell_count"] == 0
    assert summary["totals"]["realized_pnl"] == "0"
    assert summary["by_exit"] == {}
