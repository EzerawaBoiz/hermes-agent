from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class AlertDeduplicator:
    path: Path
    seen_ids: set[str] = field(init=False, default_factory=set)

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self.seen_ids = set(raw.get("seen_ids", []))
            except Exception:
                self.seen_ids = set()

    def check_and_mark(self, alert_id: str) -> bool:
        if not alert_id:
            return True
        if alert_id in self.seen_ids:
            return False
        self.seen_ids.add(alert_id)
        self.path.write_text(json.dumps({"seen_ids": sorted(self.seen_ids)}, indent=2), encoding="utf-8")
        return True
