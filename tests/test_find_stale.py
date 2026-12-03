import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from find_stale import find_stale  # noqa: E402

AS_OF = date(2026, 12, 3)


def mission(**overrides):
    base = {
        "id": "test-mission",
        "name": "Test Mission",
        "status": "operational",
        "start_date": "2015-01-01",
        "last_verified": "2026-06-01",
    }
    base.update(overrides)
    return base


def product(**overrides):
    base = {
        "id": "test-product",
        "name": "Test Product",
        "last_verified": "2026-06-01",
    }
    base.update(overrides)
    return base


def test_fresh_entry_is_not_stale():
    stale = find_stale([mission()], [], as_of=AS_OF)
    assert stale == []


def test_entry_older_than_12_months_is_stale():
    stale = find_stale([mission(last_verified="2025-01-01")], [], as_of=AS_OF)
    assert len(stale) == 1
    assert stale[0]["id"] == "test-mission"
    assert any("last_verified" in r for r in stale[0]["reasons"])


def test_entry_exactly_at_cutoff_is_not_stale():
    # 2025-12-03 is exactly 12 months before 2026-12-03.
    stale = find_stale([mission(last_verified="2025-12-03")], [], as_of=AS_OF)
    assert stale == []


def test_planned_mission_with_passed_start_date_is_stale():
    stale = find_stale(
        [mission(status="planned", start_date="2026-01-01", last_verified="2026-11-01")],
        [],
        as_of=AS_OF,
    )
    assert len(stale) == 1
    assert any("start_date" in r for r in stale[0]["reasons"])


def test_planned_mission_with_future_start_date_is_not_stale():
    stale = find_stale(
        [mission(status="planned", start_date="2028-01-01", last_verified="2026-11-01")],
        [],
        as_of=AS_OF,
    )
    assert stale == []


def test_planned_check_does_not_apply_to_products():
    """A product has no `status: planned` concept in find_stale's rules —
    only last_verified staleness applies to products."""
    stale = find_stale([], [product(last_verified="2026-11-01")], as_of=AS_OF)
    assert stale == []


def test_missing_last_verified_counts_as_stale():
    m = mission()
    del m["last_verified"]
    stale = find_stale([m], [], as_of=AS_OF)
    assert len(stale) == 1


def test_stale_product_is_reported_with_kind_product():
    stale = find_stale([], [product(last_verified="2024-01-01")], as_of=AS_OF)
    assert len(stale) == 1
    assert stale[0]["kind"] == "product"


def test_mixed_stale_and_fresh_entries():
    stale = find_stale(
        [mission(id="fresh", last_verified="2026-11-01"), mission(id="stale", last_verified="2024-01-01")],
        [],
        as_of=AS_OF,
    )
    assert [s["id"] for s in stale] == ["stale"]
