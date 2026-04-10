from __future__ import annotations

import argparse
import json

from .summary import summarize_journal


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize trading bot journal PnL by exit type")
    parser.add_argument("--journal", default="journal.jsonl", help="Path to journal JSONL")
    args = parser.parse_args()
    print(json.dumps(summarize_journal(args.journal), indent=2))


if __name__ == "__main__":
    main()
