import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from export import build_dataframes, write_exports  # noqa: E402
from lib.data_loader import load_missions, load_products  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures"


def test_build_dataframes_flattens_list_fields():
    missions = load_missions(FIXTURES / "valid" / "missions")
    products = load_products(FIXTURES / "valid" / "products")
    missions_df, products_df = build_dataframes(missions, products)
    assert len(missions_df) == 2
    assert len(products_df) == 2
    assert missions_df.loc[missions_df.id == "test-sat", "wildlife_proxies"].iloc[0] == "; ".join(
        next(m for m in missions if m["id"] == "test-sat")["wildlife_proxies"]
    )


def test_build_dataframes_adds_mission_info_columns_to_products():
    missions = load_missions(FIXTURES / "valid" / "missions")
    products = load_products(FIXTURES / "valid" / "products")
    _, products_df = build_dataframes(missions, products)
    prow = products_df.loc[products_df.id == "test-sat-product"].iloc[0]
    assert prow["mission_names"] == "Test Satellite Mission"
    assert prow["mission_platform_types"] == "satellite"
    assert prow["mission_statuses"] == "operational"


def test_build_dataframes_flattens_nested_objects():
    missions = load_missions(FIXTURES / "valid" / "missions")
    products = load_products(FIXTURES / "valid" / "products")
    missions_df, products_df = build_dataframes(missions, products)

    # mission: coverage.type -> coverage_type, coverage.regions (list) -> "; " joined
    row = missions_df.loc[missions_df.id == "test-sat"].iloc[0]
    assert row["coverage_type"] == "global"
    assert row["coverage_regions"] == "global"

    # product: resolution and revisit are nested objects with scalar subfields
    prow = products_df.loc[products_df.id == "test-sat-product"].iloc[0]
    assert prow["resolution_value_m"] == 250
    assert prow["resolution_tier"] == "hundred_to_km"
    assert prow["revisit_value_days"] == 1
    assert prow["coverage_type"] == "global"
    assert prow["coverage_regions"] == "global"
    assert row["coverage_description"] == "Global coverage every few days."


def test_build_dataframes_stringifies_list_of_dict_fields():
    missions = load_missions(FIXTURES / "valid" / "missions")
    products = load_products(FIXTURES / "valid" / "products")
    missions_df, products_df = build_dataframes(missions, products)

    row = missions_df.loc[missions_df.id == "test-sat"].iloc[0]
    assert row["providers"] == "name: Test Space Agency, type: space_agency, country: USA"
    assert row["access"] == (
        "portal: Test Portal, url: https://example.org/test-sat, method: web_download"
    )
    assert row["sources"] == (
        "id: src-1, url: https://example.org/test-sat/source, "
        "title: Test Satellite Mission Overview, accessed: 2026-01-01"
    )

    prow = products_df.loc[products_df.id == "test-sat-product"].iloc[0]
    assert prow["access"] == (
        "portal: Test Portal, url: https://example.org/test-sat-product, method: web_download"
    )


def test_write_exports_creates_three_files(tmp_path):
    missions_df, products_df = build_dataframes(
        load_missions(FIXTURES / "valid" / "missions"),
        load_products(FIXTURES / "valid" / "products"),
    )
    write_exports(missions_df, products_df, tmp_path)
    assert (tmp_path / "missions.csv").exists()
    assert (tmp_path / "products.csv").exists()
    assert (tmp_path / "rs_biodiversity_db.xlsx").exists()

    import openpyxl

    wb = openpyxl.load_workbook(tmp_path / "rs_biodiversity_db.xlsx")
    assert wb.sheetnames == ["Products", "Missions"]

    import pandas as pd

    read_missions = pd.read_csv(tmp_path / "missions.csv")
    read_products = pd.read_csv(tmp_path / "products.csv")
    assert len(read_missions) == 2
    assert len(read_products) == 2
