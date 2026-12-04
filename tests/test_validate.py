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
        ("bad-source-id.yaml", False, "src-does-not-exist"),
        ("bad-limitation-source-id.yaml", True, "src-does-not-exist"),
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


def test_bad_source_id_fixture_is_otherwise_valid(tmp_path):
    """The only thing wrong with bad-source-id.yaml is its source_id: pointing
    it at a real id in its own sources list makes it validate clean."""
    missions_dir = tmp_path / "missions"
    products_dir = tmp_path / "products"
    missions_dir.mkdir()
    products_dir.mkdir()

    text = (FIXTURES / "invalid" / "missions" / "bad-source-id.yaml").read_text()
    assert "source_id: src-does-not-exist" in text
    fixed = text.replace("source_id: src-does-not-exist", "source_id: src-1")
    (missions_dir / "bad-source-id.yaml").write_text(fixed)

    errors = validate_all(missions_dir, products_dir, VOCAB, MISSION_SCHEMA, PRODUCT_SCHEMA)
    assert errors == []


@pytest.mark.parametrize(
    "is_product,filename,content,expected_substring",
    [
        (False, "empty.yaml", "", "file is empty or not a valid YAML mapping"),
        (False, "comment-only.yaml", "# just a comment\n", "file is empty or not a valid YAML mapping"),
        (True, "a-list.yaml", "- just\n- a list\n", "file is empty or not a valid YAML mapping"),
        (False, "broken.yaml", "id: broken\nname: [unclosed\n", "YAML parse error"),
        (True, "broken-product.yaml", "id: x\n  bad: indent: here\n", "YAML parse error"),
    ],
)
def test_malformed_yaml_reports_clean_error_instead_of_crashing(
    is_product, filename, content, expected_substring, tmp_path
):
    missions_dir = tmp_path / "missions"
    products_dir = tmp_path / "products"
    missions_dir.mkdir()
    products_dir.mkdir()
    target_dir = products_dir if is_product else missions_dir
    (target_dir / filename).write_text(content)

    errors = validate_all(missions_dir, products_dir, VOCAB, MISSION_SCHEMA, PRODUCT_SCHEMA)

    assert all(isinstance(error, str) for error in errors)
    matching = [error for error in errors if expected_substring in error]
    assert len(matching) == 1
    assert filename in matching[0]


def test_product_not_listed_in_its_source_missions_products_is_rejected(tmp_path):
    """A product whose source_missions names a real mission, but that mission's
    own products list doesn't name the product back, is a broken bidirectional
    link (e.g. /add-product's step-5 linking was skipped or botched)."""
    missions_dir = tmp_path / "missions"
    products_dir = tmp_path / "products"
    missions_dir.mkdir()
    products_dir.mkdir()

    mission_text = (FIXTURES / "valid" / "missions" / "test-sat.yaml").read_text()
    mission_text = mission_text.replace("products:\n  - test-sat-product\n", "products: []\n")
    (missions_dir / "test-sat.yaml").write_text(mission_text)
    shutil.copy(
        FIXTURES / "valid" / "products" / "test-sat-product.yaml",
        products_dir / "test-sat-product.yaml",
    )

    errors = validate_all(missions_dir, products_dir, VOCAB, MISSION_SCHEMA, PRODUCT_SCHEMA)

    assert errors != []
    assert any(
        "test-sat-product" in e and "test-sat" in e and "products" in e for e in errors
    )


def test_mission_not_listed_in_its_products_source_mission_is_rejected(tmp_path):
    """The mirror of the test above, isolated to the other check: a mission's
    'products' entry must itself be listed back in that product's
    source_missions. This has to be built so the products-side check (tested
    above) stays satisfied for every product, or it would pass for the wrong
    reason — see the two mission entries' bookkeeping below."""
    missions_dir = tmp_path / "missions"
    products_dir = tmp_path / "products"
    missions_dir.mkdir()
    products_dir.mkdir()

    # test-sat still claims test-sat-product as its own (unchanged) — this is
    # the dangling claim the mission-side check must catch.
    shutil.copy(FIXTURES / "valid" / "missions" / "test-sat.yaml", missions_dir)

    # test-decom claims BOTH its own product and test-sat-product, so the
    # products-side check (product -> its source_missions' products list)
    # stays satisfied for test-sat-product once its source_missions points
    # only at test-decom, not test-sat.
    decom_text = (FIXTURES / "valid" / "missions" / "test-decom.yaml").read_text()
    decom_text = decom_text.replace(
        "products:\n  - test-decom-product\n",
        "products:\n  - test-decom-product\n  - test-sat-product\n",
    )
    (missions_dir / "test-decom.yaml").write_text(decom_text)

    shutil.copy(
        FIXTURES / "valid" / "products" / "test-decom-product.yaml", products_dir
    )
    product_text = (FIXTURES / "valid" / "products" / "test-sat-product.yaml").read_text()
    product_text = product_text.replace(
        "source_missions:\n  - test-sat\n", "source_missions:\n  - test-decom\n"
    )
    (products_dir / "test-sat-product.yaml").write_text(product_text)

    errors = validate_all(missions_dir, products_dir, VOCAB, MISSION_SCHEMA, PRODUCT_SCHEMA)

    # The products-side check must NOT have fired for test-sat-product (its
    # source_missions, test-decom, does list it back) — only the mission-side
    # check, for test-sat's dangling 'products' entry, should fire.
    assert errors != []
    assert any(
        "test-sat" in e and "test-sat-product" in e and "'products'" in e for e in errors
    )
    assert not any("lists mission" in e and "'source_missions'" in e for e in errors)


def test_malformed_yaml_does_not_hide_other_files_errors(tmp_path):
    """A broken file is reported, and the remaining valid files are still checked."""
    missions_dir = tmp_path / "missions"
    products_dir = tmp_path / "products"
    missions_dir.mkdir()
    products_dir.mkdir()
    (missions_dir / "empty.yaml").write_text("")
    shutil.copy(FIXTURES / "invalid" / "missions" / "bad-vocab-term.yaml", missions_dir)

    errors = validate_all(missions_dir, products_dir, VOCAB, MISSION_SCHEMA, PRODUCT_SCHEMA)

    assert any("empty.yaml" in e and "not a valid YAML mapping" in e for e in errors)
    assert any("not_a_real_proxy" in e for e in errors)
