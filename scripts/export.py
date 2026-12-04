#!/usr/bin/env python3
"""Export missions and products to CSV and Excel for browsing.

Flattening rules applied to every mission/product record:
  - a list-valued field (scalars or dicts) is rendered as a single string,
    its items joined with "; "; a list item that is itself a dict is
    rendered as "key: value, key: value, ..." before joining.
  - a nested object (dict) field is flattened one level into
    "parent_field" columns, e.g. coverage.type -> column coverage_type.
    If a flattened subfield is itself a list, it is joined with "; " the
    same way as a top-level list field.
  - any other (scalar) field is left as-is.

Usage:
    python scripts/export.py [--missions-dir DIR] [--products-dir DIR]
        [--out-dir DIR]

Writes out_dir/missions.csv, out_dir/products.csv, and
out_dir/rs_biodiversity_db.xlsx (sheets "Missions" and "Products").
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.data_loader import load_missions, load_products  # noqa: E402

DEFAULT_MISSIONS_DIR = REPO_ROOT / "data" / "missions"
DEFAULT_PRODUCTS_DIR = REPO_ROOT / "data" / "products"
DEFAULT_OUT_DIR = REPO_ROOT / "exports"

LIST_SEPARATOR = "; "


def _stringify_item(item):
    """Render a single list item as a string for joining.

    Only one level of dict values is handled (`f"{k}: {v}"`): if a dict
    value were ever `None` or itself a nested dict/list, it would render
    as Python's literal (`None`, `{...}`, `[...]`) rather than being
    recursively flattened. Not an issue for the current mission/product
    schemas, where list-of-dict fields (providers, access, sources) only
    ever hold scalar values.
    """
    if isinstance(item, dict):
        return ", ".join(f"{k}: {v}" for k, v in item.items())
    return str(item)


def _join_list(value: list) -> str:
    return LIST_SEPARATOR.join(_stringify_item(item) for item in value)


def _flatten_record(record: dict) -> dict:
    """Flatten a single mission/product dict into a flat row for a DataFrame.

    - list-valued fields are joined with "; "
    - one level of nested dict fields is flattened into parent_field columns
    - scalar fields pass through unchanged
    """
    row: dict = {}
    for key, value in record.items():
        if isinstance(value, dict):
            for subkey, subvalue in value.items():
                column = f"{key}_{subkey}"
                if isinstance(subvalue, list):
                    row[column] = _join_list(subvalue)
                else:
                    row[column] = subvalue
        elif isinstance(value, list):
            row[key] = _join_list(value)
        else:
            row[key] = value
    return row


def _add_mission_info_columns(product_row: dict, source_missions: list[dict]) -> None:
    """Add mission_names/mission_platform_types/mission_statuses to a flattened product row.

    Ecologists browse by product first; these columns carry just enough
    mission context (joined with "; " the same way other list fields are)
    without requiring a separate lookup into the missions sheet.
    """
    product_row["mission_names"] = LIST_SEPARATOR.join(m.get("name", "") for m in source_missions)
    product_row["mission_platform_types"] = LIST_SEPARATOR.join(
        m.get("platform_type", "") for m in source_missions
    )
    product_row["mission_statuses"] = LIST_SEPARATOR.join(
        m.get("status", "") for m in source_missions
    )


def build_dataframes(
    missions: list[dict], products: list[dict]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Convert loaded mission/product dicts into flat pandas DataFrames."""
    missions_by_id = {m["id"]: m for m in missions}
    missions_df = pd.DataFrame([_flatten_record(m) for m in missions])

    product_rows = []
    for p in products:
        row = _flatten_record(p)
        source_missions = [
            missions_by_id[mid] for mid in (p.get("source_missions") or []) if mid in missions_by_id
        ]
        _add_mission_info_columns(row, source_missions)
        product_rows.append(row)
    products_df = pd.DataFrame(product_rows)

    return missions_df, products_df


def write_exports(missions_df: pd.DataFrame, products_df: pd.DataFrame, out_dir: Path) -> None:
    """Write missions.csv, products.csv, and rs_biodiversity_db.xlsx into out_dir."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    missions_df.to_csv(out_dir / "missions.csv", index=False)
    products_df.to_csv(out_dir / "products.csv", index=False)

    with pd.ExcelWriter(out_dir / "rs_biodiversity_db.xlsx") as writer:
        products_df.to_excel(writer, sheet_name="Products", index=False)
        missions_df.to_excel(writer, sheet_name="Missions", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--missions-dir", type=Path, default=DEFAULT_MISSIONS_DIR)
    parser.add_argument("--products-dir", type=Path, default=DEFAULT_PRODUCTS_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    missions = load_missions(args.missions_dir)
    products = load_products(args.products_dir)
    missions_df, products_df = build_dataframes(missions, products)
    write_exports(missions_df, products_df, args.out_dir)

    print(
        f"Wrote {len(missions_df)} mission(s) and {len(products_df)} product(s) "
        f"to {args.out_dir}"
    )


if __name__ == "__main__":
    main()
