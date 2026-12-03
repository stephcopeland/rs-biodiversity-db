#!/usr/bin/env python3
"""Build the static, searchable site colleagues browse the database with.

No Node.js, no build step, no framework: this script only writes
out_dir/data.json (a plain JSON dump of missions/products/vocab) and
copies the plain HTML/CSS/JS files from site/src verbatim into out_dir.
All filtering/rendering logic lives in site/src/app.js and runs in the
browser against data.json.

Usage:
    python scripts/build_site.py [--missions-dir DIR] [--products-dir DIR]
        [--vocab PATH] [--src-dir DIR] [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.data_loader import load_missions, load_products, load_vocab  # noqa: E402

DEFAULT_MISSIONS_DIR = REPO_ROOT / "data" / "missions"
DEFAULT_PRODUCTS_DIR = REPO_ROOT / "data" / "products"
DEFAULT_VOCAB_PATH = REPO_ROOT / "schema" / "vocab.yaml"
DEFAULT_SRC_DIR = REPO_ROOT / "site" / "src"
DEFAULT_OUT_DIR = REPO_ROOT / "site" / "dist"

STATIC_ASSETS = ["index.html", "app.js", "style.css"]


def build_data_json(missions: list[dict], products: list[dict], vocab: dict) -> dict:
    """Assemble the dict written to data.json, verbatim from the inputs."""
    return {
        "missions": missions,
        "products": products,
        "vocab": vocab,
    }


def build_site(
    missions_dir: Path,
    products_dir: Path,
    vocab_path: Path,
    src_dir: Path,
    out_dir: Path,
) -> None:
    """Load the dataset, write out_dir/data.json, and copy the static site files."""
    missions = load_missions(missions_dir)
    products = load_products(products_dir)
    vocab = load_vocab(vocab_path)
    data = build_data_json(missions, products, vocab)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "data.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    src_dir = Path(src_dir)
    for filename in STATIC_ASSETS:
        shutil.copy(src_dir / filename, out_dir / filename)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--missions-dir", type=Path, default=DEFAULT_MISSIONS_DIR)
    parser.add_argument("--products-dir", type=Path, default=DEFAULT_PRODUCTS_DIR)
    parser.add_argument("--vocab", type=Path, default=DEFAULT_VOCAB_PATH)
    parser.add_argument("--src-dir", type=Path, default=DEFAULT_SRC_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    build_site(args.missions_dir, args.products_dir, args.vocab, args.src_dir, args.out_dir)

    print(f"Wrote site (data.json + static assets) to {args.out_dir}")


if __name__ == "__main__":
    main()
