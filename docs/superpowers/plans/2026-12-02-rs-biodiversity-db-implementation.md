# Remote Sensing Biodiversity DB — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the open source tooling for the remote sensing biodiversity database — schemas, validation, exports, static site, agent prompts, Claude Code commands, and CI — and prove the whole pipeline end-to-end with one real mission.

**Architecture:** Two YAML entry types (`data/missions/*.yaml`, `data/products/*.yaml`) validated against JSON Schemas, with a shared Python data-loader used by a validator, a CSV/Excel exporter, and a static-site builder. A Claude Code command layer (`.claude/commands/*.md`) wraps shared agent prompts (`agent/prompts/*.md`) to research, extract, translate, verify, and PR new or updated entries. GitHub Actions validates every PR and republishes exports + site on merge.

**Tech Stack:** Python 3.11+, PyYAML, `jsonschema`, pandas, openpyxl, pytest. Static site is plain HTML/CSS/vanilla JS (no Node/build step) so it stays simple for non-engineer colleagues to read and tweak. GitHub Actions for CI/CD.

**Spec:** `docs/superpowers/specs/2026-12-02-rs-biodiversity-db-design.md`

## Global Constraints

- Code is MIT-licensed; data is CC-BY 4.0 (`LICENSE`, `DATA_LICENSE`).
- Dependencies are limited to PyYAML, `jsonschema`, pandas, openpyxl, pytest — no Node.js/build toolchain anywhere in the repo.
- Every mission/product entry requires at least one `sources` item and a `last_verified` date — the validator must reject entries missing either.
- Controlled, growable vocab lists (`wildlife_proxies`, `measurement_categories`, `sensor_types`) live only in `schema/vocab.yaml`; JSON Schemas must not hardcode a second copy of those lists (they hardcode only the fixed enums: `platform_type`, `status`, `environment`, `cost_tier`, `normalized_level`, `review_status`, `coverage.type`, `resolution.tier`).
- Nothing in this plan auto-merges data changes — the pilot task ends at an open PR / local commit for human review, never a push straight to `main`.
- No engineering-only fields (orbit parameters, band wavelengths, etc.) — every schema field must be answerable in plain language by a non-specialist.

## Review Focus

- A mission/product file's `id` doesn't match its filename, or two files share an `id` — breaks every link that assumes ids are unique and stable. Covered in Task 5.
- A product's `source_missions` lists a mission id that doesn't exist (or a mission's `products` list points at a missing product) — produces a broken link the site would render silently. Covered in Task 5.
- An entry has zero items in `sources`, or cites a `source_id` that isn't in its own `sources` list — breaks the "every fact has a source" guarantee invisibly. Covered in Task 5.
- A `wildlife_proxies`/`measurement_categories`/`sensor_types` value is misspelled relative to `schema/vocab.yaml` (e.g. `Habitat_Structure` vs `habitat_structure`) — the entry validates as a free string but silently drops out of every site filter built from the vocab list. Covered in Task 5.
- A `planned` mission has no `date_confidence`, or a `decommissioned` mission has no `end_date` — an inaccurate/stale-looking entry that still passes naive type checking. Covered in Task 3 (schema `if/then`) and Task 5 (tests).

---

## File Structure

```
rs-biodiversity-db/
  LICENSE                      # MIT
  DATA_LICENSE                 # CC-BY 4.0
  README.md
  CONTRIBUTING.md
  requirements.txt
  .gitignore
  schema/
    vocab.yaml
    mission.schema.json
    product.schema.json
  docs/
    glossary.md
    processing-levels.md
  data/
    missions/
    products/
  scripts/
    lib/data_loader.py
    validate.py
    export.py
    build_site.py
  tests/
    fixtures/valid/missions/*.yaml
    fixtures/valid/products/*.yaml
    fixtures/invalid/missions/*.yaml
    fixtures/invalid/products/*.yaml
    test_validate.py
    test_export.py
    test_build_site.py
    test_agent_docs.py
    test_commands.py
  agent/
    style-guide.md
    prompts/gather.md
    prompts/extract.md
    prompts/translate.md
    prompts/verify.md
  .claude/
    commands/add-mission.md
    commands/update-mission.md
    commands/find-new-missions.md
    commands/refresh-stale.md
  site/
    src/index.html
    src/app.js
    src/style.css
    dist/                      # build output, gitignored
  exports/                     # build output, gitignored
  .github/
    workflows/validate.yml
    workflows/publish.yml
```

---

### Task 1: Repo scaffolding and licensing

**Files:**
- Create: `LICENSE`, `DATA_LICENSE`, `requirements.txt`, `.gitignore`, `README.md` (stub), `data/missions/.gitkeep`, `data/products/.gitkeep`

**Interfaces:**
- Produces: `requirements.txt` pinning `pyyaml`, `jsonschema`, `pandas`, `openpyxl`, `pytest` (any current stable versions); `.gitignore` excluding `site/dist/`, `exports/`, `__pycache__/`, `.venv/`.

- [ ] **Step 1: Create directory skeleton** for every path listed in File Structure above (empty dirs get `.gitkeep`).
- [ ] **Step 2: Write `LICENSE`** (standard MIT text, copyright holder = repo owner) and `DATA_LICENSE` (standard CC-BY 4.0 text/link) at repo root.
- [ ] **Step 3: Write `requirements.txt`** listing the five packages above.
- [ ] **Step 4: Write `.gitignore`** excluding `site/dist/`, `exports/`, `__pycache__/`, `*.pyc`, `.venv/`, `.DS_Store`.
- [ ] **Step 5: Write stub `README.md`** with a one-paragraph project description (from the design doc's Context) and a "Status: under construction" note — full README content comes in Task 11.
- [ ] **Step 6: Verify** — run `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` and confirm it completes with no errors.
- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "chore: repo scaffolding, licenses, dependencies"
```

---

### Task 2: Controlled vocabulary and reference docs

**Files:**
- Create: `schema/vocab.yaml`, `docs/glossary.md`, `docs/processing-levels.md`

**Interfaces:**
- Produces: `schema/vocab.yaml` with top-level keys `wildlife_proxies`, `measurement_categories`, `sensor_types` — each a list of `{key: <snake_case id>, label: <plain-language display name>, description: <1-sentence ecologist-facing definition>}`. These three keys and this shape are what Tasks 3, 5, 7, and 9 read.

- [ ] **Step 1: Write `schema/vocab.yaml`** with:
  - `wildlife_proxies`: `habitat_structure`, `vegetation_condition`, `land_cover_change`, `human_disturbance`, `environmental_conditions`, `connectivity`, `direct_detection` — each with a plain-language label and description per the design doc's proxy list.
  - `measurement_categories`: a starter list of ecologist-facing categories (e.g. `vegetation_greenness`, `canopy_structure`, `surface_temperature`, `water_extent`, `snow_cover`, `soil_moisture`, `fire_burned_area`, `night_lights`, `land_cover`, `elevation_terrain`, `sea_surface_temperature`, `ocean_color`, `sea_ice`) — this list is expected to grow as entries are added.
  - `sensor_types`: starter list (e.g. `multispectral`, `hyperspectral`, `thermal`, `radar`, `lidar`, `rgb_camera`) with plain-language descriptions.
- [ ] **Step 2: Write `docs/glossary.md`** — one entry per `sensor_types` value (and any other jargon a non-specialist would hit, e.g. "revisit time", "swath", "orthomosaic"), each in 1–2 plain sentences, cross-linked from vocab entries by key name.
- [ ] **Step 3: Write `docs/processing-levels.md`** — the normalized-level mapping table: a row per common non-NASA label (ESA L1C → L1, ESA L2A → L2, Planet "Basic/ortho" → L1, Planet "Surface Reflectance" → L2, Planet "Analysis Ready" → L3, NEON L1 → L1, NEON L3 → L3, drone orthomosaic → L3, "not applicable" fallback → `NA`) with a one-line plain-language meaning for each of L0–L4.
- [ ] **Step 4: Verify** — `python3 -c "import yaml; d=yaml.safe_load(open('schema/vocab.yaml')); assert set(d) >= {'wildlife_proxies','measurement_categories','sensor_types'}; print('ok')"` prints `ok`.
- [ ] **Step 5: Commit**

```bash
git add schema/vocab.yaml docs/glossary.md docs/processing-levels.md
git commit -m "docs: controlled vocabulary, glossary, processing-level mapping"
```

---

### Task 3: Mission JSON Schema

**Files:**
- Create: `schema/mission.schema.json`

**Interfaces:**
- Consumes: enum value sets fixed in this task (below); `schema/vocab.yaml` keys are referenced by name in comments but **not** embedded as a JSON Schema `enum` (vocab membership is checked in Python in Task 5, not by this schema).
- Produces: a schema validating objects with exactly these top-level required keys: `id`, `name`, `providers`, `platform_type`, `status`, `start_date`, `coverage`, `environment`, `summary`, `sensor_types`, `measurement_categories`, `wildlife_proxies`, `cost_tier`, `access`, `sources`, `last_verified`, `verified_by`, `review_status`. Optional: `aliases`, `end_date`, `date_confidence`, `example_uses`, `products`, `notes`.

Field shapes (JSON Schema `type`/`enum` to encode):
```
id: string, pattern ^[a-z0-9-]+$
name: string
aliases: array of string
providers: array of { name: string, type: enum[space_agency, commercial, ngo, academic, government], country: string }, minItems 1
platform_type: enum[satellite, constellation, airborne, drone]
status: enum[planned, operational, degraded, decommissioned]
start_date: string
end_date: string or null
date_confidence: enum[confirmed, estimated]
coverage: { type: enum[global, regional, tasking, campaign], description: string, regions: array of string }
environment: array of enum[land, freshwater, marine], minItems 1
summary: string
sensor_types: array of string, minItems 1          # checked against vocab.yaml in Python
measurement_categories: array of string, minItems 1 # checked against vocab.yaml in Python
wildlife_proxies: array of string, minItems 1        # checked against vocab.yaml in Python
example_uses: array of { description: string, citation: string or null, source_id: string (optional) }
cost_tier: enum[free_open, free_registration, research_access, commercial]
access: array of { portal: string, url: string, method: enum[web_download, api, gee, planetary_computer, cloud_bucket, other] }, minItems 1
products: array of string (product ids)
sources: array of { id: string, url: string, title: string, accessed: string }, minItems 1
last_verified: string
verified_by: string
review_status: enum[agent-verified, human-reviewed, human-fact-checked]
notes: string or null
```
Conditional rules (`if`/`then`):
- `if status == planned then require date_confidence`
- `if status == decommissioned then require end_date, and end_date must not be null`

- [ ] **Step 1: Write `schema/mission.schema.json`** (JSON Schema draft 2020-12) implementing the field shapes and the two conditional rules above.
- [ ] **Step 2: Verify** — `python3 -c "import json; json.load(open('schema/mission.schema.json')); print('valid json')"` succeeds (full validation behavior is exercised by Task 5's tests).
- [ ] **Step 3: Commit**

```bash
git add schema/mission.schema.json
git commit -m "feat: mission JSON schema"
```

---

### Task 4: Product JSON Schema

**Files:**
- Create: `schema/product.schema.json`

**Interfaces:**
- Produces: a schema validating objects with required keys: `id`, `name`, `source_missions`, `producer`, `summary`, `provider_level_label`, `normalized_level`, `status`, `status_date`, `formats`, `wildlife_proxies`, `resolution`, `revisit`, `coverage`, `ready_to_use`, `access`, `sources`, `last_verified`, `verified_by`, `review_status`.

Field shapes:
```
id: string, pattern ^[a-z0-9-]+$
name: string
source_missions: array of string (mission ids), minItems 1
producer: string
summary: string
provider_level_label: string
normalized_level: enum[L0, L1, L2, L3, L4, NA]
status: enum[released, provisional, in_development, planned]
status_date: string
formats: array of string, minItems 1
wildlife_proxies: array of string, minItems 1   # checked against vocab.yaml in Python
resolution: { value_m: number or null, tier: enum[sub_meter, meter_to_ten, ten_to_hundred, hundred_to_km, over_km], plain_text: string }
revisit: { value_days: number or null, plain_text: string }
coverage: { type: enum[global, regional, tasking, campaign], regions: array of string }
ready_to_use: boolean
access: array of { portal: string, url: string, method: enum[web_download, api, gee, planetary_computer, cloud_bucket, other] }, minItems 1
sources: array of { id: string, url: string, title: string, accessed: string }, minItems 1
last_verified: string
verified_by: string
review_status: enum[agent-verified, human-reviewed, human-fact-checked]
```

- [ ] **Step 1: Write `schema/product.schema.json`** implementing the shapes above.
- [ ] **Step 2: Verify** — `python3 -c "import json; json.load(open('schema/product.schema.json')); print('valid json')"` succeeds.
- [ ] **Step 3: Commit**

```bash
git add schema/product.schema.json
git commit -m "feat: product JSON schema"
```

---

### Task 5: Data loader and validator

**Files:**
- Create: `scripts/lib/__init__.py`, `scripts/lib/data_loader.py`, `scripts/validate.py`
- Test: `tests/test_validate.py`
- Create fixtures, split into `missions/` and `products/` subdirectories (mirroring the real `data/missions/` vs `data/products/` split, since `load_missions`/`load_products` load every `*.yaml` in a given directory without filtering by shape):
  - `tests/fixtures/valid/missions/test-sat.yaml`, `tests/fixtures/valid/missions/test-decom.yaml`
  - `tests/fixtures/valid/products/test-sat-product.yaml`, `tests/fixtures/valid/products/test-decom-product.yaml`
  - `tests/fixtures/invalid/missions/`: `id-mismatch.yaml`, `no-sources.yaml`, `bad-vocab-term.yaml`, `planned-no-confidence.yaml`, `decommissioned-no-end-date.yaml` (all mission-shaped — `no-sources`/`bad-vocab-term` could apply to either type; missions were chosen for consistency, and `planned-no-confidence`/`decommissioned-no-end-date` must be missions since those if/then conditionals exist only in `mission.schema.json`)
  - `tests/fixtures/invalid/products/`: `dangling-source-mission.yaml` (product-shaped, `source_missions: [does-not-exist]`)

**Interfaces:**
- Produces (used by Tasks 6 and 7): `load_vocab(vocab_path: Path) -> dict`, `load_yaml_dir(dir_path: Path) -> list[tuple[dict, Path]]`, `load_missions(dir_path: Path) -> list[dict]`, `load_products(dir_path: Path) -> list[dict]` in `scripts/lib/data_loader.py`. `load_yaml_dir` on a nonexistent or empty directory returns `[]`, not an error — needed so validate/export/site-build can run cleanly against the real `data/missions/`+`data/products/` before Task 12 adds content.
- Produces: `validate_all(missions_dir: Path, products_dir: Path, vocab_path: Path, mission_schema_path: Path, product_schema_path: Path) -> list[str]` in `scripts/validate.py`, returning a list of human-readable error strings (empty list = valid). `main()` wraps this with `argparse` (flags `--missions-dir`, `--products-dir`, `--vocab`, `--mission-schema`, `--product-schema`, all defaulting to the real repo paths) and calls `sys.exit(1)` if any errors, printing each.
- Vocab-membership checks compare each entry's `wildlife_proxies`/`measurement_categories`/`sensor_types` string values against the set of `key` fields in the matching `schema/vocab.yaml` list (each vocab item is `{key, label, description}` — compare against `key`, not the whole object).

- [ ] **Step 1: Write two valid mission fixtures and their linked product fixtures**: `test-sat` (status `operational`) and `test-decom` (status `decommissioned`, with `end_date` set) in `tests/fixtures/valid/missions/`, each with a minimal but complete set of required fields, one `sources` entry, `wildlife_proxies`/`measurement_categories`/`sensor_types` values taken from `schema/vocab.yaml`'s `key`s, and `products: [test-sat-product]` / `products: [test-decom-product]`. Their linked product fixtures go in `tests/fixtures/valid/products/`, each setting matching `source_missions`.
- [ ] **Step 2: Write six invalid fixtures**: five in `tests/fixtures/invalid/missions/`, one in `tests/fixtures/invalid/products/`, per the Files list above — each a copy of the relevant valid fixture with exactly one defect: `id-mismatch.yaml` has `id: something-else`; `dangling-source-mission.yaml` is a copy of `test-sat-product.yaml` with `source_missions: [does-not-exist]`; `no-sources.yaml` has `sources: []`; `bad-vocab-term.yaml` has `wildlife_proxies: [not_a_real_proxy]`; `planned-no-confidence.yaml` has `status: planned` with no `date_confidence`; `decommissioned-no-end-date.yaml` has `status: decommissioned`, `end_date: null`.
- [ ] **Step 3: Write failing tests in `tests/test_validate.py`**:

```python
def test_valid_fixtures_pass():
    errors = validate_all(FIXTURES / "valid" / "missions", FIXTURES / "valid" / "products", VOCAB, MISSION_SCHEMA, PRODUCT_SCHEMA)
    assert errors == []

@pytest.mark.parametrize("fixture_name,is_product,expected_substring", [
    ("id-mismatch.yaml", False, "id"),
    ("dangling-source-mission.yaml", True, "does-not-exist"),
    ("no-sources.yaml", False, "sources"),
    ("bad-vocab-term.yaml", False, "not_a_real_proxy"),
    ("planned-no-confidence.yaml", False, "date_confidence"),
    ("decommissioned-no-end-date.yaml", False, "end_date"),
])
def test_each_invalid_fixture_is_rejected(fixture_name, is_product, expected_substring, tmp_path):
    # Build tmp_path/missions and tmp_path/products. Copy every file from
    # tests/fixtures/valid/{missions,products} into the matching tmp_path subdir
    # (so cross-references like products[] / source_missions[] still resolve),
    # then copy the one invalid fixture from tests/fixtures/invalid/{missions,products}/<fixture_name>
    # into tmp_path/products or tmp_path/missions per is_product, OVERWRITING the valid
    # file of the same base name where one exists (e.g. invalid missions/id-mismatch.yaml
    # overwrites valid missions/test-sat.yaml's role by being the only file with that content —
    # implementer's choice how to avoid an id collision with the untouched valid fixtures;
    # simplest is to copy invalid fixtures into an otherwise-empty tmp_path, since none of
    # these six defects depend on a *second*, unrelated valid entry being present).
    # Run validate_all(tmp_path / "missions", tmp_path / "products", VOCAB, MISSION_SCHEMA, PRODUCT_SCHEMA),
    # assert errors is non-empty and one error contains expected_substring.
    ...
```
(Implementer fills in the fixture-copying helper; the assertions above are fixed. Simplest correct approach: each invalid-fixture test only needs that one invalid file in its directory, plus the complementary directory empty or containing only what the specific defect needs — e.g. `dangling-source-mission.yaml` needs an empty `missions/` dir precisely so `does-not-exist` really doesn't exist.)

- [ ] **Step 4: Run tests to verify they fail** — `pytest tests/test_validate.py -v` fails with `ModuleNotFoundError` or `NameError` (nothing implemented yet).
- [ ] **Step 5: Implement `scripts/lib/data_loader.py`** with the four functions in Interfaces. `load_yaml_dir` reads every `*.yaml` in a directory (skip `.gitkeep`), returns `(parsed_dict, path)` pairs. `load_missions`/`load_products` call it and attach nothing extra (the dict's own `id` field is authoritative).
- [ ] **Step 6: Implement `scripts/validate.py`**: `validate_all` loads vocab + schemas once, then for every mission/product file: (a) JSON-Schema-validates it, collecting `jsonschema` error messages; (b) checks `id` matches the filename stem; (c) checks vocab membership for `wildlife_proxies`/`measurement_categories` (missions and products)/`sensor_types` (missions) against `schema/vocab.yaml`; (d) checks every `products` id on a mission exists in the loaded products, and every `source_missions` id on a product exists in the loaded missions; (e) checks `id` uniqueness within each of the two sets. Each failure appends one descriptive string naming the file and the problem.
- [ ] **Step 7: Run tests to verify they pass** — `pytest tests/test_validate.py -v` passes.
- [ ] **Step 8: Commit**

```bash
git add scripts/lib tests/fixtures tests/test_validate.py scripts/validate.py
git commit -m "feat: data loader and validator with fixtures"
```

---

### Task 6: CSV/Excel export

**Files:**
- Create: `scripts/export.py`
- Test: `tests/test_export.py`

**Interfaces:**
- Consumes: `load_missions`, `load_products` from Task 5's `scripts/lib/data_loader.py`.
- Produces: `build_dataframes(missions: list[dict], products: list[dict]) -> tuple[pandas.DataFrame, pandas.DataFrame]` and `write_exports(missions_df, products_df, out_dir: Path) -> None` writing `out_dir/missions.csv`, `out_dir/products.csv`, `out_dir/rs_biodiversity_db.xlsx` (sheets named `Missions` and `Products`).

- [ ] **Step 1: Write failing test**

```python
def test_build_dataframes_flattens_list_fields():
    missions = load_missions(FIXTURES / "valid" / "missions")
    products = load_products(FIXTURES / "valid" / "products")
    missions_df, products_df = build_dataframes(missions, products)
    assert len(missions_df) == 2
    assert len(products_df) == 2
    assert missions_df.loc[missions_df.id == "test-sat", "wildlife_proxies"].iloc[0] == "; ".join(
        next(m for m in missions if m["id"] == "test-sat")["wildlife_proxies"]
    )

def test_write_exports_creates_three_files(tmp_path):
    missions_df, products_df = build_dataframes(load_missions(FIXTURES / "valid" / "missions"), load_products(FIXTURES / "valid" / "products"))
    write_exports(missions_df, products_df, tmp_path)
    assert (tmp_path / "missions.csv").exists()
    assert (tmp_path / "products.csv").exists()
    assert (tmp_path / "rs_biodiversity_db.xlsx").exists()
```

- [ ] **Step 2: Run tests to verify they fail** — `pytest tests/test_export.py -v` fails (no module).
- [ ] **Step 3: Implement `scripts/export.py`**: `build_dataframes` converts each mission/product dict to a flat row, joining any list-valued field with `"; "` (e.g. `aliases`, `wildlife_proxies`, `measurement_categories`, `sensor_types`, `regions`, `formats`, `source_missions`, `products`), leaving scalar fields as-is, and flattening one level of nested object (e.g. `coverage.type` → column `coverage_type`). `write_exports` writes the two CSVs and one `.xlsx` with `pandas.ExcelWriter`. Also add a `main()` with `argparse` (`--missions-dir`, `--products-dir`, `--out-dir`, defaults to real repo paths) calling both functions.
- [ ] **Step 4: Run tests to verify they pass** — `pytest tests/test_export.py -v` passes.
- [ ] **Step 5: Commit**

```bash
git add scripts/export.py tests/test_export.py
git commit -m "feat: CSV/Excel export"
```

---

### Task 7: Static site builder

**Files:**
- Create: `scripts/build_site.py`, `site/src/index.html`, `site/src/app.js`, `site/src/style.css`
- Test: `tests/test_build_site.py`

**Interfaces:**
- Consumes: `load_missions`, `load_products`, `load_vocab` from Task 5.
- Produces: `build_data_json(missions: list[dict], products: list[dict], vocab: dict) -> dict` (shape `{"missions": [...], "products": [...], "vocab": {...}}`, all three verbatim from the inputs) and `build_site(missions_dir: Path, products_dir: Path, vocab_path: Path, src_dir: Path, out_dir: Path) -> None`, which writes `out_dir/data.json` and copies `src_dir/index.html`, `src_dir/app.js`, `src_dir/style.css` into `out_dir`.

- [ ] **Step 1: Write failing test**

```python
def test_build_site_writes_data_json_and_copies_assets(tmp_path):
    build_site(FIXTURES / "valid" / "missions", FIXTURES / "valid" / "products", VOCAB, SITE_SRC, tmp_path)
    data = json.loads((tmp_path / "data.json").read_text())
    assert {m["id"] for m in data["missions"]} == {"test-sat", "test-decom"}
    assert (tmp_path / "index.html").exists()
    assert (tmp_path / "app.js").exists()
    assert (tmp_path / "style.css").exists()
```

- [ ] **Step 2: Run test to verify it fails** — `pytest tests/test_build_site.py -v` fails.
- [ ] **Step 3: Write `site/src/index.html`**: a single page with a `<table id="results">` placeholder, a filter bar `<div id="filters">` with controls for wildlife proxy, platform type, status, environment, cost tier, and resolution tier (populated from `vocab` at runtime), and a `<script src="app.js">` / `<link rel="stylesheet" href="style.css">`.
- [ ] **Step 4: Write `site/src/app.js`**: on load, `fetch('data.json')`, build filter `<select>`/checkbox options from `data.vocab`, render `data.missions` joined with `data.products` (via `products`/`source_missions`) as rows (name, status, proxies, resolution tier, revisit, cost tier, access links), and re-render on any filter change. Plain ES6, no framework, no build step.
- [ ] **Step 5: Write `site/src/style.css`**: minimal readable styling for the table and filter bar.
- [ ] **Step 6: Implement `scripts/build_site.py`**: `build_data_json` returns the dict shape above; `build_site` calls it, writes `out_dir/data.json` (creating `out_dir` if needed), and `shutil.copy`s the three `src_dir` files into `out_dir`. Add `main()` with `argparse` (`--missions-dir`, `--products-dir`, `--vocab`, `--src-dir`, `--out-dir`, defaulting to real repo paths).
- [ ] **Step 7: Run test to verify it passes** — `pytest tests/test_build_site.py -v` passes.
- [ ] **Step 8: Manual verification** — run `python scripts/build_site.py --missions-dir tests/fixtures/valid/missions --products-dir tests/fixtures/valid/products --out-dir /tmp/site-preview` then open `/tmp/site-preview/index.html` in a browser; confirm the two test missions render and changing a filter changes the visible rows.
- [ ] **Step 9: Commit**

```bash
git add scripts/build_site.py site/src tests/test_build_site.py
git commit -m "feat: static site builder"
```

---

### Task 8: CI workflows

**Files:**
- Create: `.github/workflows/validate.yml`, `.github/workflows/publish.yml`

**Interfaces:**
- Consumes: `scripts/validate.py`, `scripts/export.py`, `scripts/build_site.py`, `requirements.txt` (all from prior tasks) — no new Python interfaces produced.

- [ ] **Step 1: Write `.github/workflows/validate.yml`**: triggers on `pull_request`; steps: checkout, `actions/setup-python` (3.11), `pip install -r requirements.txt`, `python scripts/validate.py`.
- [ ] **Step 2: Write `.github/workflows/publish.yml`**: triggers on `push` to `main`; steps: checkout, setup-python, `pip install -r requirements.txt`, `python scripts/validate.py`, `python scripts/export.py --out-dir exports`, `python scripts/build_site.py --out-dir site/dist`, then publish `site/dist` plus `exports/` to GitHub Pages (via `actions/upload-pages-artifact` + `actions/deploy-pages`, copying `exports/*.csv` and `exports/*.xlsx` into the artifact directory before upload so they're downloadable from the published site).
- [ ] **Step 3: Verify** — `python3 -c "import yaml; yaml.safe_load(open('.github/workflows/validate.yml')); yaml.safe_load(open('.github/workflows/publish.yml')); print('valid yaml')"` succeeds; re-run `python scripts/validate.py`, `python scripts/export.py --out-dir exports`, `python scripts/build_site.py --out-dir site/dist` locally against `tests/fixtures/valid/missions` and `tests/fixtures/valid/products` (via the `--missions-dir`/`--products-dir` CLI flags) to confirm the exact commands the workflow runs succeed.
- [ ] **Step 4: Commit**

```bash
git add .github/workflows
git commit -m "ci: validate on PR, export+publish site on merge to main"
```

---

### Task 9: Agent style guide and prompts

**Files:**
- Create: `agent/style-guide.md`, `agent/prompts/gather.md`, `agent/prompts/extract.md`, `agent/prompts/translate.md`, `agent/prompts/verify.md`
- Test: `tests/test_agent_docs.py`

**Interfaces:**
- Produces: four prompt files, each with a top-level `## Input` and `## Output` section (consumed by Task 10's command files, which chain them in that order: gather → extract → translate → verify).

- [ ] **Step 1: Write failing test**

```python
@pytest.mark.parametrize("name", ["gather.md", "extract.md", "translate.md", "verify.md"])
def test_prompt_has_input_and_output_sections(name):
    text = (AGENT_PROMPTS / name).read_text()
    assert "## Input" in text and "## Output" in text

def test_style_guide_covers_every_wildlife_proxy():
    vocab = load_vocab(VOCAB)
    text = (AGENT_DIR / "style-guide.md").read_text()
    for proxy in vocab["wildlife_proxies"]:
        assert proxy["key"] in text
```

- [ ] **Step 2: Run test to verify it fails** — `pytest tests/test_agent_docs.py -v` fails.
- [ ] **Step 3: Write `agent/style-guide.md`**: plain-language writing rules for `summary`/`example_uses`/resolution `plain_text`/revisit `plain_text` fields — each rule paired with a jargon→plain example; include one paragraph per `wildlife_proxies` key (named by its `key`) explaining in one sentence what evidence qualifies an entry for that tag.
- [ ] **Step 4: Write `agent/prompts/gather.md`**: `## Input` = a mission/product name or candidate url; body = the source hierarchy from the design doc (official agency/company pages & portals → peer-reviewed literature → CEOS MIM/OSCAR/eoPortal for leads/cross-checks only → news), instructing the agent to record every source it uses with url/title/date; `## Output` = a raw-facts list with one source citation per fact.
- [ ] **Step 5: Write `agent/prompts/extract.md`**: `## Input` = the gather step's raw-facts list; body = instructions to map facts onto the exact `schema/mission.schema.json`/`schema/product.schema.json` fields, using `schema/vocab.yaml` for proxy/category/sensor-type values and `docs/processing-levels.md` for the normalized level, leaving a field explicitly marked "unknown" rather than guessing; `## Output` = a draft YAML file per schema.
- [ ] **Step 6: Write `agent/prompts/translate.md`**: `## Input` = a draft YAML file; body = apply `agent/style-guide.md` to `summary`, `example_uses`, and the `plain_text` fields; `## Output` = the same YAML with those fields rewritten in plain language.
- [ ] **Step 7: Write `agent/prompts/verify.md`**: `## Input` = a translated draft YAML plus its `sources` list; body = instructs a fresh pass to re-open each cited source and confirm every field it supports, flagging (not silently fixing) anything unsupported or where the source has since changed; `## Output` = the draft YAML plus a list of flagged fields for human attention.
- [ ] **Step 8: Run test to verify it passes** — `pytest tests/test_agent_docs.py -v` passes.
- [ ] **Step 9: Commit**

```bash
git add agent tests/test_agent_docs.py
git commit -m "docs: agent style guide and gather/extract/translate/verify prompts"
```

---

### Task 10: Claude Code commands

**Files:**
- Create: `.claude/commands/add-mission.md`, `.claude/commands/update-mission.md`, `.claude/commands/find-new-missions.md`, `.claude/commands/refresh-stale.md`
- Test: `tests/test_commands.py`

**Interfaces:**
- Consumes: `agent/prompts/{gather,extract,translate,verify}.md` (Task 9), `scripts/validate.py` (Task 5).

- [ ] **Step 1: Write failing test**

```python
@pytest.mark.parametrize("name", ["add-mission.md", "update-mission.md", "find-new-missions.md", "refresh-stale.md"])
def test_command_has_description_frontmatter(name):
    text = (COMMANDS_DIR / name).read_text()
    assert text.startswith("---\n") and "description:" in text

@pytest.mark.parametrize("name,must_reference", [
    ("add-mission.md", ["gather.md", "extract.md", "translate.md", "verify.md", "scripts/validate.py"]),
    ("update-mission.md", ["gather.md", "verify.md", "scripts/validate.py"]),
    ("find-new-missions.md", ["gather.md"]),
    ("refresh-stale.md", ["update-mission", "last_verified"]),
])
def test_command_references_required_files(name, must_reference):
    text = (COMMANDS_DIR / name).read_text()
    for ref in must_reference:
        assert ref in text
```

- [ ] **Step 2: Run test to verify it fails** — `pytest tests/test_commands.py -v` fails.
- [ ] **Step 3: Write `.claude/commands/add-mission.md`**: frontmatter `description: Research and add a new mission/product entry to the database`; body walks the four prompts in order (gather → extract → translate → verify) on `$ARGUMENTS` (the mission name), writes the resulting file(s) to `data/missions/` and `data/products/`, runs `scripts/validate.py`, fixes any validation errors, and opens a PR summarizing the new entry and listing any fields the verify step flagged.
- [ ] **Step 4: Write `.claude/commands/update-mission.md`**: same shape, taking an existing mission id in `$ARGUMENTS`, re-running `gather.md` and `verify.md` against the current file to refresh status/products/levels/access, bumping `last_verified`, running `scripts/validate.py`, and opening a PR with a diff summary.
- [ ] **Step 5: Write `.claude/commands/find-new-missions.md`**: takes an optional category in `$ARGUMENTS`; runs `gather.md`-style web research against CEOS MIM/OSCAR/eoPortal/agency & commercial lists filtered for biodiversity relevance, and reports a list of candidate names not already present in `data/missions/`, leaving the user to choose which to run `/add-mission` on next (it does not write files itself).
- [ ] **Step 6: Write `.claude/commands/refresh-stale.md`**: lists every mission/product whose `last_verified` is older than a threshold (12 months) or whose `status: planned` `start_date` has passed, then for each one the user confirms, runs the same steps as `update-mission`.
- [ ] **Step 7: Run test to verify it passes** — `pytest tests/test_commands.py -v` passes.
- [ ] **Step 8: Commit**

```bash
git add .claude/commands tests/test_commands.py
git commit -m "feat: add-mission, update-mission, find-new-missions, refresh-stale commands"
```

---

### Task 11: README and CONTRIBUTING

**Files:**
- Modify: `README.md`
- Create: `CONTRIBUTING.md`

- [ ] **Step 1: Rewrite `README.md`**: project purpose (from the design doc Context), what's in the repo, how to browse (link to the published GitHub Pages site and to `exports/`), and how the data is licensed.
- [ ] **Step 2: Write `CONTRIBUTING.md`**: how to install (`pip install -r requirements.txt`), how to run `scripts/validate.py` locally before pushing, and step-by-step instructions for a colleague to run `/add-mission <name>`, `/update-mission <id>`, `/find-new-missions`, and `/refresh-stale` in Claude Code, review the diff it produces, and open the PR for human review.
- [ ] **Step 3: Verify** — read both files through once for accuracy against the actual commands/paths built in Tasks 1–10.
- [ ] **Step 4: Commit**

```bash
git add README.md CONTRIBUTING.md
git commit -m "docs: README and CONTRIBUTING"
```

---

### Task 12: End-to-end pilot on one real mission

**Files:**
- Create: `data/missions/gedi.yaml`, `data/products/gedi-l2a-canopy-height.yaml` (and any other GEDI product the pilot surfaces, e.g. `gedi-l4a-biomass.yaml`)

- [ ] **Step 1:** Run `/add-mission GEDI` in Claude Code inside the repo and let it go through gather → extract → translate → verify.
- [ ] **Step 2:** Read the generated YAML files in full; hand-check every fact against its cited source (this is the human-fact-check pass — set `review_status: human-fact-checked` once done).
- [ ] **Step 3:** Run `python scripts/validate.py`; fix anything it flags.
- [ ] **Step 4:** Run `python scripts/export.py` and `python scripts/build_site.py`; open the built `site/dist/index.html` and confirm GEDI appears, is filterable by its wildlife proxies, and its access links work.
- [ ] **Step 5:** Commit the result as the first real content (not pushed to `main` directly — stage it as a branch/PR per `CONTRIBUTING.md`, for the user to review and merge).

```bash
git checkout -b add-gedi
git add data/missions/gedi.yaml data/products/gedi-*.yaml
git commit -m "data: add GEDI mission and canopy-height/biomass products"
```

- [ ] **Step 6:** Report back: did gather/extract/translate/verify each behave as intended, did validate.py's checks catch anything real, and is the site output usable — any of the four prompts or three scripts that need a follow-up fix before scaling to the rest of the ~50-entry first release.

---

## Self-Review Notes

- **Spec coverage:** Context/Goals → Tasks 1–12 collectively; Non-/anti-goals → enforced by Global Constraints and the "no auto-merge" rule in Task 12; Data model (missions + products, linking, provenance, review_status) → Tasks 3–5; Outputs for browsing → Tasks 6–7; Agent workflow & commands → Tasks 9–10; Initial population → Task 12 proves the pipeline on 1 entry; populating the remaining ~49 for the first release is follow-up work using the shipped `/add-mission` command, not further coded tasks (flagged in Task 12 Step 6 as the handoff point). Licensing/scaffolding/CI → Tasks 1, 8, 11.
- **Vocab drift risk**, called out in Global Constraints, is enforced in code only in Task 5 (Python membership check) — Tasks 3–4 deliberately don't duplicate those lists into the JSON Schemas.
- **Provenance scoping call:** the design doc's "fields reference source ids" is implemented at v1 as "every entry has ≥1 source, and `example_uses[].source_id` optionally references one" rather than per-field citation on every schema field — finer-grained citation is left for a later iteration if the pilot (Task 12) shows it's needed.
