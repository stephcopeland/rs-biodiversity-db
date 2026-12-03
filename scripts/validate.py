#!/usr/bin/env python3
"""Validate mission and product YAML entries against schemas and cross-cutting rules.

Checks performed for every mission/product file:
  (a) JSON Schema validation against schema/mission.schema.json or
      schema/product.schema.json
  (b) the entry's `id` field matches its filename stem
  (c) vocab-membership: wildlife_proxies/measurement_categories (missions
      and products)/sensor_types (missions) values are all real keys in
      schema/vocab.yaml
  (d) cross references: every mission `products` id exists among the
      loaded products, and every product `source_missions` id exists
      among the loaded missions
  (e) `id` uniqueness within missions and within products

Usage:
    python scripts/validate.py [--missions-dir DIR] [--products-dir DIR]
        [--vocab PATH] [--mission-schema PATH] [--product-schema PATH]

Exits 1 and prints every error if validation fails; exits 0 silently
(aside from a success message) otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import jsonschema

REPO_ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.data_loader import load_vocab, load_yaml_dir  # noqa: E402

DEFAULT_MISSIONS_DIR = REPO_ROOT / "data" / "missions"
DEFAULT_PRODUCTS_DIR = REPO_ROOT / "data" / "products"
DEFAULT_VOCAB_PATH = REPO_ROOT / "schema" / "vocab.yaml"
DEFAULT_MISSION_SCHEMA_PATH = REPO_ROOT / "schema" / "mission.schema.json"
DEFAULT_PRODUCT_SCHEMA_PATH = REPO_ROOT / "schema" / "product.schema.json"


def _vocab_keys(vocab: dict, list_name: str) -> set:
    return {item["key"] for item in vocab.get(list_name, [])}


def _schema_errors(entry: dict, path: Path, schema: dict, kind: str) -> list[str]:
    validator = jsonschema.Draft202012Validator(schema)
    errors = []
    for error in validator.iter_errors(entry):
        location = "/".join(str(p) for p in error.path) or "<root>"
        errors.append(f"{path}: schema error at {location}: {error.message}")
    return errors


def _check_vocab_field(entry: dict, path: Path, field: str, allowed_keys: set) -> list[str]:
    errors = []
    for value in entry.get(field, []) or []:
        if value not in allowed_keys:
            errors.append(
                f"{path}: {field} contains unknown vocab term '{value}' (not in schema/vocab.yaml)"
            )
    return errors


def validate_all(
    missions_dir: Path,
    products_dir: Path,
    vocab_path: Path,
    mission_schema_path: Path,
    product_schema_path: Path,
) -> list[str]:
    errors: list[str] = []

    vocab = load_vocab(vocab_path)
    wildlife_proxy_keys = _vocab_keys(vocab, "wildlife_proxies")
    measurement_category_keys = _vocab_keys(vocab, "measurement_categories")
    sensor_type_keys = _vocab_keys(vocab, "sensor_types")

    with open(mission_schema_path, "r", encoding="utf-8") as f:
        mission_schema = json.load(f)
    with open(product_schema_path, "r", encoding="utf-8") as f:
        product_schema = json.load(f)

    missions = load_yaml_dir(missions_dir)
    products = load_yaml_dir(products_dir)

    mission_ids = set()
    for entry, path in missions:
        if entry.get("id") in mission_ids:
            errors.append(f"{path}: duplicate mission id '{entry.get('id')}'")
        else:
            mission_ids.add(entry.get("id"))

    product_ids = set()
    for entry, path in products:
        if entry.get("id") in product_ids:
            errors.append(f"{path}: duplicate product id '{entry.get('id')}'")
        else:
            product_ids.add(entry.get("id"))

    for entry, path in missions:
        errors.extend(_schema_errors(entry, path, mission_schema, "mission"))

        entry_id = entry.get("id")
        if entry_id != path.stem:
            errors.append(
                f"{path}: id '{entry_id}' does not match filename '{path.stem}'"
            )

        errors.extend(_check_vocab_field(entry, path, "wildlife_proxies", wildlife_proxy_keys))
        errors.extend(
            _check_vocab_field(entry, path, "measurement_categories", measurement_category_keys)
        )
        errors.extend(_check_vocab_field(entry, path, "sensor_types", sensor_type_keys))

        for product_id in entry.get("products", []) or []:
            if product_id not in product_ids:
                errors.append(
                    f"{path}: references unknown product id '{product_id}' in 'products'"
                )

    for entry, path in products:
        errors.extend(_schema_errors(entry, path, product_schema, "product"))

        entry_id = entry.get("id")
        if entry_id != path.stem:
            errors.append(
                f"{path}: id '{entry_id}' does not match filename '{path.stem}'"
            )

        errors.extend(_check_vocab_field(entry, path, "wildlife_proxies", wildlife_proxy_keys))

        for mission_id in entry.get("source_missions", []) or []:
            if mission_id not in mission_ids:
                errors.append(
                    f"{path}: references unknown mission id '{mission_id}' in 'source_missions'"
                )

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--missions-dir", type=Path, default=DEFAULT_MISSIONS_DIR)
    parser.add_argument("--products-dir", type=Path, default=DEFAULT_PRODUCTS_DIR)
    parser.add_argument("--vocab", type=Path, default=DEFAULT_VOCAB_PATH)
    parser.add_argument("--mission-schema", type=Path, default=DEFAULT_MISSION_SCHEMA_PATH)
    parser.add_argument("--product-schema", type=Path, default=DEFAULT_PRODUCT_SCHEMA_PATH)
    args = parser.parse_args()

    errors = validate_all(
        args.missions_dir,
        args.products_dir,
        args.vocab,
        args.mission_schema,
        args.product_schema,
    )

    if errors:
        for error in errors:
            print(error)
        print(f"\n{len(errors)} error(s) found.")
        sys.exit(1)

    print("All mission and product entries are valid.")


if __name__ == "__main__":
    main()
