import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from validate import validate_all  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures"
VOCAB = REPO_ROOT / "schema" / "vocab.yaml"
MISSION_SCHEMA = REPO_ROOT / "schema" / "mission.schema.json"
PRODUCT_SCHEMA = REPO_ROOT / "schema" / "product.schema.json"


def test_valid_fixtures_pass():
    errors = validate_all(
        FIXTURES / "valid" / "missions",
        FIXTURES / "valid" / "products",
        VOCAB,
        MISSION_SCHEMA,
        PRODUCT_SCHEMA,
    )
    assert errors == []


@pytest.mark.parametrize(
    "fixture_name,is_product,expected_substring",
    [
        ("id-mismatch.yaml", False, "id"),
        ("dangling-source-mission.yaml", True, "does-not-exist"),
        ("no-sources.yaml", False, "sources"),
        ("bad-vocab-term.yaml", False, "not_a_real_proxy"),
        ("planned-no-confidence.yaml", False, "date_confidence"),
        ("decommissioned-no-end-date.yaml", False, "end_date"),
    ],
)
def test_each_invalid_fixture_is_rejected(fixture_name, is_product, expected_substring, tmp_path):
    missions_dir = tmp_path / "missions"
    products_dir = tmp_path / "products"
    missions_dir.mkdir()
    products_dir.mkdir()

    invalid_subdir = "products" if is_product else "missions"
    target_dir = products_dir if is_product else missions_dir
    src = FIXTURES / "invalid" / invalid_subdir / fixture_name
    shutil.copy(src, target_dir / fixture_name)

    errors = validate_all(missions_dir, products_dir, VOCAB, MISSION_SCHEMA, PRODUCT_SCHEMA)

    assert errors != []
    assert any(expected_substring in error for error in errors)


def test_load_yaml_dir_empty_or_missing_returns_empty_list(tmp_path):
    from lib.data_loader import load_yaml_dir

    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    assert load_yaml_dir(empty_dir) == []

    missing_dir = tmp_path / "does-not-exist"
    assert load_yaml_dir(missing_dir) == []
