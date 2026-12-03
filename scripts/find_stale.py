#!/usr/bin/env python3
"""Find mission/product entries that are stale, per `/refresh-stale`'s two
rules, without spending agent tokens reading every file to check dates:

  - `last_verified` is more than 12 months before today, or
  - it is a mission with `status: planned` whose `start_date` has already
    passed.

Usage:
    python scripts/find_stale.py [--missions-dir DIR] [--products-dir DIR]
        [--months 12] [--as-of YYYY-MM-DD] [--format text|json]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.data_loader import load_missions, load_products  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent


def _parse_date(value: str | None) -> date | None:
    if not value or value == "unknown":
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _months_before(as_of: date, months: int) -> date:
    year = as_of.year
    month = as_of.month - months
    while month <= 0:
        month += 12
        year -= 1
    day = min(as_of.day, 28)  # avoid day-of-month overflow across months
    return date(year, month, day)


def find_stale(
    missions: list[dict], products: list[dict], months: int = 12, as_of: date | None = None
) -> list[dict]:
    as_of = as_of or date.today()
    cutoff = _months_before(as_of, months)
    stale = []

    for kind, entries in (("mission", missions), ("product", products)):
        for entry in entries:
            entry_id = entry.get("id", "<unknown id>")
            reasons = []

            last_verified = _parse_date(entry.get("last_verified"))
            if last_verified is None or last_verified < cutoff:
                reasons.append(f"last_verified={entry.get('last_verified')!r} older than {months} months")

            if kind == "mission" and entry.get("status") == "planned":
                start_date = _parse_date(entry.get("start_date"))
                if start_date and start_date < as_of:
                    reasons.append(f"status=planned but start_date={entry['start_date']} has passed")

            if reasons:
                stale.append(
                    {
                        "id": entry_id,
                        "kind": kind,
                        "name": entry.get("name"),
                        "last_verified": entry.get("last_verified"),
                        "reasons": reasons,
                    }
                )

    return stale


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--missions-dir", type=Path, default=REPO_ROOT / "data" / "missions")
    parser.add_argument("--products-dir", type=Path, default=REPO_ROOT / "data" / "products")
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--as-of", help="override today's date, format YYYY-MM-DD (mainly for testing)")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args()

    as_of = _parse_date(args.as_of) if args.as_of else None
    missions = load_missions(args.missions_dir)
    products = load_products(args.products_dir)
    stale = find_stale(missions, products, months=args.months, as_of=as_of)

    if args.format == "json":
        print(json.dumps(stale, indent=2))
    else:
        if not stale:
            print("no stale entries found")
        for row in stale:
            print(f"{row['kind']:<8} {row['id']:<30} {row['name']}")
            for reason in row["reasons"]:
                print(f"           - {reason}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
