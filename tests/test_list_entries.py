import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from list_entries import resolve, summarize  # noqa: E402
from lib.data_loader import load_missions, load_products  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures"


def test_summarize_missions_includes_id_name_aliases():
    missions = load_missions(FIXTURES / "valid" / "missions")
    rows = summarize(missions, "mission")
    assert {
        "id": "test-sat",
        "name": "Test Satellite Mission",
        "kind": "mission",
        "aliases": [],
    } in rows


def test_summarize_products():
    products = load_products(FIXTURES / "valid" / "products")
    rows = summarize(products, "product")
    assert all(row["kind"] == "product" for row in rows)
    assert {row["id"] for row in rows} == {"test-sat-product", "test-decom-product"}


def test_resolve_matches_by_id_name_or_alias():
    rows = [
        {"kind": "mission", "id": "landsat-7-etm", "name": "Landsat 7 ETM+", "aliases": ["Landsat 7", "L7"]},
        {"kind": "mission", "id": "sentinel-2", "name": "Sentinel-2", "aliases": []},
    ]
    assert resolve("Landsat 7", rows) == [rows[0]]
    assert resolve("L7", rows) == [rows[0]]
    assert resolve("Landsat 7 ETM+", rows) == [rows[0]]
    assert resolve("sentinel-2", rows) == [rows[1]]
    assert resolve("does-not-exist", rows) == []


def test_resolve_is_case_insensitive():
    rows = [{"kind": "mission", "id": "sentinel-2", "name": "Sentinel-2", "aliases": []}]
    assert resolve("SENTINEL-2", rows) == rows
