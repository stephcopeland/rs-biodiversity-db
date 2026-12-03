#!/usr/bin/env python3
"""List every mission/product's id, name, and aliases — the mechanical
lookup that `/add-product` (resolving `source_missions`) and
`/find-new-missions` (excluding already-present candidates) need, done
without spending any agent tokens reading every file in `data/` itself.

Usage:
    python scripts/list_entries.py [--missions-dir DIR] [--products-dir DIR]
        [--kind missions|products|all] [--format text|json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.data_loader import load_missions, load_products  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent


def summarize(entries: list[dict], kind: str) -> list[dict]:
    rows = []
    for entry in entries:
        rows.append(
            {
                "kind": kind,
                "id": entry.get("id"),
                "name": entry.get("name"),
                "aliases": entry.get("aliases", []) or [],
            }
        )
    return rows


def resolve(query: str, rows: list[dict]) -> list[dict]:
    """Match a candidate name/id against id, name, and aliases
    (case-insensitive). Used by /add-product to find a mission that's
    tracked under a different slug than a draft guessed."""
    q = query.strip().lower()
    matches = []
    for row in rows:
        candidates = [row["id"] or "", row["name"] or "", *(row["aliases"] or [])]
        if any(q == c.strip().lower() for c in candidates):
            matches.append(row)
    return matches


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--missions-dir", type=Path, default=REPO_ROOT / "data" / "missions")
    parser.add_argument("--products-dir", type=Path, default=REPO_ROOT / "data" / "products")
    parser.add_argument("--kind", choices=["missions", "products", "all"], default="all")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument(
        "--resolve", help="look up a single name/id/alias instead of listing everything"
    )
    args = parser.parse_args()

    rows = []
    if args.kind in ("missions", "all"):
        rows += summarize(load_missions(args.missions_dir), "mission")
    if args.kind in ("products", "all"):
        rows += summarize(load_products(args.products_dir), "product")

    if args.resolve:
        rows = resolve(args.resolve, rows)

    if args.format == "json":
        print(json.dumps(rows, indent=2))
    else:
        if not rows:
            print("(no entries found)")
        for row in rows:
            alias_text = f" (aka {', '.join(row['aliases'])})" if row["aliases"] else ""
            print(f"{row['kind']:<8} {row['id']:<30} {row['name']}{alias_text}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
