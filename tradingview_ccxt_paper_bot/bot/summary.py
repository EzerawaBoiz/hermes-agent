from __future__ import annotations

import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any


def _fmt_decimal(value: Decimal, *, places: int = 2) -> str:
    quant = Decimal("1") if places == 0 else Decimal("0." + ("0" * (places - 1)) + "1")
    return format(value.quantize(quant), "f")


def summarize_journal(path: str | Path) -> dict[str, Any]:
    journal_path = Path(path)
    if not journal_path.exists():
        return {
            "totals": {"filled_sell_count": 0, "realized_pnl": "0"},
            "by_exit": {},
        }

    filled_sell_count = 0
    realized_pnl = Decimal("0")
    grouped: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "pnl": Decimal("0")})

    for line in journal_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("status") != "filled" or row.get("action") != "sell":
            continue
        filled_sell_count += 1
        pnl = Decimal(str(row.get("pnl", "0")))
        realized_pnl += pnl
        reason = row.get("signal_reason", "") or row.get("reason", "") or "unknown"
        tp_level = row.get("tp_level", "") or "none"
        key = f"{reason}:{tp_level}"
        grouped[key]["count"] += 1
        grouped[key]["pnl"] += pnl

    by_exit = {
        key: {"count": value["count"], "pnl": _fmt_decimal(value["pnl"])}
        for key, value in grouped.items()
    }
    return {
        "totals": {
            "filled_sell_count": filled_sell_count,
            "realized_pnl": _fmt_decimal(realized_pnl),
        },
        "by_exit": by_exit,
    }
