#!/usr/bin/env python3
"""Add a product id to a mission's `products` list, as the small, reviewable,
line-level edit `/add-product` step 5 describes — not a full YAML re-dump,
which would reformat (and diff-pollute) the rest of the mission file.

Usage:
    python scripts/link_product.py <product-id> <mission-id> [<mission-id> ...]
        [--missions-dir DIR]

For each mission id given, if the product id is not already in that
mission's `products` list, appends it (creating the `products:` block,
placed right before `sources:`, if the mission has none yet). Leaves
every other line of the file untouched. Prints one line per mission
reporting whether it was changed or already linked.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

LIST_ITEM_RE = re.compile(r"^\s*-\s*(.+?)\s*$")


def _products_block_bounds(lines: list[str]) -> tuple[int, int] | None:
    """Return (start, end) line indices [start, end) of the `products:`
    key's list items, or None if there's no `products:` top-level key."""
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^products:\s*(#.*)?$", line):
            start = i
            break
    if start is None:
        return None
    end = start + 1
    while end < len(lines) and LIST_ITEM_RE.match(lines[end]):
        end += 1
    return start, end


def _insertion_point_for_new_block(lines: list[str]) -> int:
    """Where to insert a brand-new `products:` block: right before
    `sources:`, matching the real mission files' field order; falls back to
    end of file if `sources:` isn't found (shouldn't happen on a valid
    entry, since `sources` is required)."""
    for i, line in enumerate(lines):
        if re.match(r"^sources:\s*(#.*)?$", line):
            return i
    return len(lines)


def link_product_into_mission(mission_path: Path, product_id: str) -> bool:
    """Returns True if the file was changed, False if product_id was
    already present in the mission's `products` list."""
    text = mission_path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)

    bounds = _products_block_bounds(lines)
    if bounds is not None:
        start, end = bounds
        existing_ids = [
            LIST_ITEM_RE.match(lines[i]).group(1) for i in range(start + 1, end)
        ]
        if product_id in existing_ids:
            return False
        new_line = f"  - {product_id}\n"
        lines.insert(end, new_line)
    else:
        insert_at = _insertion_point_for_new_block(lines)
        block = [f"products:\n", f"  - {product_id}\n"]
        lines[insert_at:insert_at] = block

    mission_path.write_text("".join(lines), encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product_id")
    parser.add_argument("mission_ids", nargs="+")
    parser.add_argument("--missions-dir", type=Path, default=REPO_ROOT / "data" / "missions")
    args = parser.parse_args()

    exit_code = 0
    for mission_id in args.mission_ids:
        mission_path = args.missions_dir / f"{mission_id}.yaml"
        if not mission_path.exists():
            print(f"error: no mission file at {mission_path}")
            exit_code = 1
            continue
        # Sanity check the file is still valid YAML with the id we expect,
        # without touching its formatting.
        with open(mission_path, "r", encoding="utf-8") as f:
            parsed = yaml.safe_load(f) or {}
        if parsed.get("id") != mission_id:
            print(f"error: {mission_path} has id={parsed.get('id')!r}, expected {mission_id!r}")
            exit_code = 1
            continue

        changed = link_product_into_mission(mission_path, args.product_id)
        if changed:
            print(f"linked {args.product_id} into {mission_path}")
        else:
            print(f"{args.product_id} already linked in {mission_path}")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
