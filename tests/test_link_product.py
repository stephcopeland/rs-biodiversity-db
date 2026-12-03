import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from link_product import link_product_into_mission  # noqa: E402

MISSION_WITH_PRODUCTS = """\
id: test-sat
name: Test Satellite Mission
status: operational
products:
  - existing-product
sources:
  - id: src-1
    url: https://example.org
"""

MISSION_WITHOUT_PRODUCTS = """\
id: test-sat
name: Test Satellite Mission
status: operational
sources:
  - id: src-1
    url: https://example.org
"""


def test_appends_to_existing_products_list(tmp_path):
    path = tmp_path / "test-sat.yaml"
    path.write_text(MISSION_WITH_PRODUCTS)

    changed = link_product_into_mission(path, "new-product")

    assert changed is True
    text = path.read_text()
    assert "  - existing-product\n" in text
    assert "  - new-product\n" in text
    # existing-product must still come before new-product (append, not reorder)
    assert text.index("existing-product") < text.index("new-product")


def test_creates_products_block_before_sources_when_absent(tmp_path):
    path = tmp_path / "test-sat.yaml"
    path.write_text(MISSION_WITHOUT_PRODUCTS)

    changed = link_product_into_mission(path, "new-product")

    assert changed is True
    text = path.read_text()
    assert "products:\n  - new-product\n" in text
    assert text.index("products:") < text.index("sources:")


def test_does_not_duplicate_already_linked_product(tmp_path):
    path = tmp_path / "test-sat.yaml"
    path.write_text(MISSION_WITH_PRODUCTS)

    changed = link_product_into_mission(path, "existing-product")

    assert changed is False
    text = path.read_text()
    assert text.count("existing-product") == 1


def test_leaves_unrelated_lines_untouched(tmp_path):
    path = tmp_path / "test-sat.yaml"
    path.write_text(MISSION_WITH_PRODUCTS)
    original_lines = MISSION_WITH_PRODUCTS.splitlines()

    link_product_into_mission(path, "new-product")

    new_lines = path.read_text().splitlines()
    # every original line should still be present, in order, in the result
    it = iter(new_lines)
    for line in original_lines:
        assert line in it  # consumes iterator up to (and including) a match; raises if absent
