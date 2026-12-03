"""Shared data-loading helpers for the rs-biodiversity-db scripts.

These functions are the single place where mission/product/vocab YAML
files are read off disk. Downstream tooling (validator, exporter,
site builder) should always go through here rather than re-implementing
directory scans, so that behavior like "missing directory -> []" stays
consistent everywhere.
"""

from __future__ import annotations

from pathlib import Path

import yaml


def load_vocab(vocab_path: Path) -> dict:
    """Load the controlled vocabulary YAML file into a dict.

    The returned dict has the top-level keys from schema/vocab.yaml
    (wildlife_proxies, measurement_categories, sensor_types), each a
    list of {key, label, description} dicts.
    """
    with open(vocab_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_yaml_dir(dir_path: Path) -> list[tuple[dict, Path]]:
    """Load every *.yaml file directly inside dir_path.

    Returns a list of (parsed_dict, path) pairs. A nonexistent or empty
    directory returns an empty list rather than raising, so callers can
    run cleanly against the real data/ directories before they have any
    content.
    """
    dir_path = Path(dir_path)
    if not dir_path.is_dir():
        return []

    results = []
    for path in sorted(dir_path.glob("*.yaml")):
        if path.name == ".gitkeep":
            continue
        with open(path, "r", encoding="utf-8") as f:
            parsed = yaml.safe_load(f)
        results.append((parsed, path))
    return results


def load_missions(dir_path: Path) -> list[dict]:
    """Load all mission YAML files from dir_path as a list of dicts."""
    return [parsed for parsed, _path in load_yaml_dir(dir_path)]


def load_products(dir_path: Path) -> list[dict]:
    """Load all product YAML files from dir_path as a list of dicts."""
    return [parsed for parsed, _path in load_yaml_dir(dir_path)]
