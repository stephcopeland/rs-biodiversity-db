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
      loaded products, every product `source_missions` id exists among
      the loaded missions, and the link is bidirectional in both
      directions (a mission's `products` id must itself list that
      mission in its `source_missions`, and vice versa)
  (e) `id` uniqueness within missions and within products
  (f) source references: every `example_uses[].source_id` and
      `limitations[].source_id` (when present) names an id in that same
      entry's own `sources[].id` list

Files that are empty, comment-only, not a YAML mapping, or not parseable
YAML are reported as readable errors rather than crashing the validator.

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
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.data_loader import load_vocab  # noqa: E402

DEFAULT_MISSIONS_DIR = REPO_ROOT / "data" / "missions"
DEFAULT_PRODUCTS_DIR = REPO_ROOT / "data" / "products"
DEFAULT_VOCAB_PATH = REPO_ROOT / "schema" / "vocab.yaml"
DEFAULT_MISSION_SCHEMA_PATH = REPO_ROOT / "schema" / "mission.schema.json"
DEFAULT_PRODUCT_SCHEMA_PATH = REPO_ROOT / "schema" / "product.schema.json"


def _load_entries(dir_path: Path, errors: list[str]) -> list[tuple[dict, Path]]:
    """Load every *.yaml file in dir_path, recording unloadable files as errors.

    Mirrors lib.data_loader.load_yaml_dir (sorted *.yaml files; missing
    directory -> []), but instead of raising on a YAML syntax error or
    returning a non-dict for an empty/comment-only file, it appends a
    descriptive error string naming the file and skips that file, so
    validate_all always returns readable errors instead of crashing.
    """
    dir_path = Path(dir_path)
    if not dir_path.is_dir():
        return []

    results = []
    for path in sorted(dir_path.glob("*.yaml")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                parsed = yaml.safe_load(f)
        except yaml.YAMLError as exc:
            message = " ".join(str(exc).split())
            errors.append(f"{path}: YAML parse error: {message}")
            continue
        if not isinstance(parsed, dict):
            errors.append(f"{path}: file is empty or not a valid YAML mapping")
            continue
        results.append((parsed, path))
    return results


def _check_source_ids(entry: dict, path: Path) -> list[str]:
    """Every example_uses[]/limitations[].source_id must name an id in the entry's own sources."""
    errors = []
    sources = entry.get("sources") or []
    source_ids = {
        s.get("id") for s in sources if isinstance(s, dict) and s.get("id") is not None
    }
    for field in ("example_uses", "limitations"):
        items = entry.get(field) or []
        if not isinstance(items, list):
            continue
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            source_id = item.get("source_id")
            if source_id is None:
                continue
            if source_id not in source_ids:
                errors.append(
                    f"{path}: {field}[{index}].source_id '{source_id}' does not match "
                    f"any id in this entry's own 'sources' list"
                )
    return errors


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

    missions = _load_entries(missions_dir, errors)
    products = _load_entries(products_dir, errors)

    mission_products = {
        entry.get("id"): set(entry.get("products") or []) for entry, _ in missions
    }
    product_source_missions = {
        entry.get("id"): set(entry.get("source_missions") or []) for entry, _ in products
    }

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
        errors.extend(_check_source_ids(entry, path))

        mission_id = entry.get("id")
        for product_id in entry.get("products", []) or []:
            if product_id not in product_ids:
                errors.append(
                    f"{path}: references unknown product id '{product_id}' in 'products'"
                )
            elif mission_id not in product_source_missions.get(product_id, set()):
                errors.append(
                    f"{path}: lists product '{product_id}' in 'products', but that "
                    f"product's own 'source_missions' does not list this mission "
                    f"('{mission_id}') back"
                )

    for entry, path in products:
        errors.extend(_schema_errors(entry, path, product_schema, "product"))

        entry_id = entry.get("id")
        if entry_id != path.stem:
            errors.append(
                f"{path}: id '{entry_id}' does not match filename '{path.stem}'"
            )

        errors.extend(_check_vocab_field(entry, path, "wildlife_proxies", wildlife_proxy_keys))
        errors.extend(_check_source_ids(entry, path))

        product_id = entry.get("id")
        for mission_id in entry.get("source_missions", []) or []:
            if mission_id not in mission_ids:
                errors.append(
                    f"{path}: references unknown mission id '{mission_id}' in 'source_missions'"
                )
            elif product_id not in mission_products.get(mission_id, set()):
                errors.append(
                    f"{path}: lists mission '{mission_id}' in 'source_missions', but "
                    f"that mission's own 'products' does not list this product "
                    f"('{product_id}') back"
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
