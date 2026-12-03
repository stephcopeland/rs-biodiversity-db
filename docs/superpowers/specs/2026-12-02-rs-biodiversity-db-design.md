# Design: Remote Sensing for Wildlife Biodiversity — Open Source Database + Research Agent

## Context / Intent

Ecologists and wildlife biologists rarely look past Landsat and MODIS. One reason is that the existing mission catalogues (CEOS MIM, WMO OSCAR, eoPortal) are written for remote sensing engineers: full of jargon and instrument specs, with no indication of what a sensor tells you about habitat or wildlife. This project builds two things:

1. **A plain-language, open source database** of remote sensing sources. It covers spaceborne, crewed airborne, and drone sources from space agencies, commercial companies, NGOs, and academia, and includes current, planned, and historical/decommissioned missions. Each entry describes what the source can tell an ecologist, including the many *proxies* wildlife researchers care about: habitat, environmental conditions, human disturbance, and connectivity.
2. **An open source research agent and workflow** that the user and colleagues run to add missions and keep entries current. The field changes fast, so keeping the database current matters as much as how complete it is at launch.

Users: ecologists and wildlife biologists who are comfortable with GitHub and the command line but are not remote sensing specialists.

## Goals
- For any source, a colleague can quickly answer: **when** (dates), **where** (coverage), **what** (what it measures, in ecological terms), **how often** (revisit), **how fine** (spatial resolution), **how to get it** (access), **format** (file types), **cost** (free or paid), and **how far processed** (data level and status).
- Searchable by wildlife-relevant need ("I need human disturbance at <10 m"), not only by mission name.
- Every fact has a source link and a last-verified date.
- Any colleague can run an update and submit it as a reviewable pull request.

## Non-goals
- Satellite animal-tracking systems (Argos, ICARUS) are out of scope.
- Ground sensors (camera traps, acoustic recorders) are out of scope.
- No engineering-level specs (orbit parameters, band centre wavelengths, detector details) beyond what an ecologist needs. Entries link out to CEOS/eoPortal for those.
- The project does not host or redistribute the data itself. It only points to where the data lives.

## Anti-goals (failure even if it "works")
- Entries that read like a CEOS spec sheet.
- Unsourced or invented facts, especially on planned missions and processing status.
- A database that goes stale without anyone noticing.
- Agent edits that reach the main database without a human reviewing them.

## Approaches considered
All three share the same data layer: one file per mission in a GitHub repo, checked against a schema, with auto-generated spreadsheet and web page exports.
1. **Claude Code commands in the repo.** Least code to build, but requires Claude Code.
2. **Standalone Python tool on the Claude API (Agent SDK).** Can run on a schedule, but is more code and needs an API key.
3. **Provider-neutral agent framework.** Most open, but the most work and the least reliable.

**Chosen: 1 now, 2 later.** The agent instructions live in plain markdown that both runners read, so the scheduled Python runner can be added without changing the data or the prompts.

## Decided by the user
- Audience and the core fields listed under Goals.
- Wildlife-proxy tags, plain-language resolution, free/paid, and one entry per mission or sensor with its ready-to-use products listed underneath.
- A **processing level per product** (NASA L0–L4 style), with its current status, so that in-progress processing on newer missions is visible.
- Drones and airborne programs are in scope. Satellite animal tracking is out.
- **Environments:** land, freshwater, and marine (ocean colour, sea surface temperature, sea ice, etc.).
- **Derived and multi-source products are in** (Hansen GFC, ESA WorldCover, HLS, GEDI+Landsat canopy height, night-lights composites). They are stored as their own entries and linked to every mission they draw on.
- **First release:** about 50 well-reviewed key sources covering every platform type, proxy, and environment. After that, the database grows in batches.
- Open source, shared GitHub repo. Colleagues can use git and the command line.
- Runner: Claude Code commands now, Python tool later.

## Data model
There are two entry types, each stored as one YAML file:
- `data/missions/<id>.yaml` for missions, sensors, airborne programs, and drone programs.
- `data/products/<id>.yaml` for every product, whether a mission's own or a derived/multi-source map. Each product lists the mission ids it uses (`source_missions: [...]`), and each mission page shows its linked products.

**What counts as one mission entry (my call):**
- One entry per mission family when the data are interchangeable to a user. Sentinel-2A/B/C is one entry, with its units listed with their own dates. So is Landsat 8/9, and so is PlanetScope (its sensor generations are noted).
- Separate entries for different instruments on a shared platform: MODIS and ASTER, not "Terra".
- Older generations with different sensors get their own entries (e.g. Landsat 4–5 TM, Landsat 7 ETM+).
- Drone sensor *categories* (thermal, multispectral, lidar drones) go into a plain-language guide page in `docs/`, not into entries. Entries are only for real programs and open datasets.

Mission fields:
- **Identity:** id, name, aliases, provider(s), provider type (space agency / commercial / NGO / academic), country or agency.
- **Platform type:** satellite, constellation, crewed airborne program, or drone program/dataset.
- **When:** status (planned / operational / degraded / decommissioned), launch or start date, end date (actual or planned), and a date-confidence note for planned missions.
- **Where:** coverage type (global / regional / on-demand tasking / campaign sites), plain description, regions.
- **What:** plain-language summary; sensor type in plain words (multispectral, hyperspectral, thermal, radar, lidar, etc.), with each type linked to a glossary entry; measurement categories (controlled vocabulary).
- **Wildlife proxies** (controlled vocabulary): habitat structure, vegetation condition/productivity, land cover and change, human disturbance (night lights, roads, settlements, fire), environmental conditions (temperature, water, snow, soil moisture), connectivity/fragmentation, direct detection (counting animals).
- **Example uses:** 1–3 ecology examples, with citations where they exist.
- **How often:** revisit as a value plus plain text ("every 5 days", "one-off campaign", "on request").
- **How fine:** resolution in metres plus a plain tier, e.g. <1 m "large animals, tree crowns"; 1–10 m "individual trees"; 10–100 m "fields, forest stands"; 100 m–1 km "landscapes"; >1 km "regions".
- **Cost/licence:** free and open / free with registration / research-access programs (e.g. NASA CSDA, ESA Third Party Missions, NICFI) / commercial.
- **Access:** list of portal name, URL, and method (web download, API, Google Earth Engine, Planetary Computer, AWS, etc.).
- **Environment:** land / freshwater / marine (one or more).
- **Provenance:** see below.

Product fields: name, plain description, `source_missions`, producer (may differ from the mission provider), the provider's own level label, normalized level, status (released / provisional / in development / planned) with date, formats (GeoTIFF/COG, HDF5, NetCDF, LAS/LAZ, Zarr, …), and access links. Each product also carries its **own** wildlife proxies, resolution, revisit, coverage, and dates, plus a ready-to-use flag (yes = a finished map an ecologist can load directly). **My call:** search filters run on products, and mission-level tags are a summary of their products. This stops a 10 m mission from matching "night lights at 10 m" just because one of its bands is coarse.

**Normalized level (my call):** best-effort L0–L4, or "not applicable", always next to the provider's own label. A short mapping table in `docs/processing-levels.md` gives the defaults for common non-NASA labels (ESA L1C/L2A, Planet ortho/surface reflectance, NEON L1/L3, drone orthomosaic → L3-ish).

**Provenance (my call):**
- Each entry keeps a source list (URL, title, date accessed). Each field references the source id(s) that support it.
- `last_verified` and `verified_by` are recorded per entry. Staleness is per entry.
- `review_status` has three values: `agent-verified` (the verifier subagent passed it), `human-reviewed` (a PR was merged), and `human-fact-checked` (a reviewer checked each fact against its source). The site shows which level an entry has reached.

The schema is a JSON Schema (`schema/mission.schema.json`) and is the single source of truth. Controlled vocabularies and the glossary live in `schema/vocab.yaml` and `docs/glossary.md`.

## Outputs for browsing
- `exports/missions.csv`, `exports/products.csv`, and an Excel workbook, regenerated on every merge.
- A static, searchable web page on GitHub Pages, with filters for wildlife proxy, resolution tier, revisit, status, free/paid, and platform type.
- GitHub Actions validates the schema on every PR and rebuilds the exports and site on merge.

## Agent workflow (Claude Code, `.claude/` in the repo)
Commands:
- `/add-mission <name>`: research a mission and create its file.
- `/update-mission <id>`: re-verify an entry and update status, products, levels, and access.
- `/find-new-missions [category]`: discovery sweep that lists candidates not yet in the database. The user chooses which to add.
- `/refresh-stale`: list entries past a staleness threshold, and planned missions whose expected launch date has passed, then update them.

Steps for each mission:
1. **Gather.** Use the source hierarchy: official agency or company pages and data portals, then peer-reviewed literature, then CEOS MIM/OSCAR/eoPortal (used for leads and cross-checks only), then news.
2. **Extract** facts into the schema, citing a source for each.
3. **Translate** into plain language for ecologists (style guide in `agent/style-guide.md`).
4. **Verify.** A separate verifier subagent checks each fact against its cited source and flags anything unsupported.
5. **Validate** the file against the schema.
6. **Open a PR** with a summary of changes and a list of uncertain or unverified fields for the human reviewer.

Prompts live in `agent/prompts/*.md`. The Claude Code commands are thin wrappers around them, so the later Python runner reuses the same files.

## Initial population
- **First release, about 50 entries.** Hand-pick a core set that covers every platform type (satellite, constellation, airborne, drone), every wildlife proxy, all three environments, all statuses (planned, operational, decommissioned), and a mix of free and commercial sources. It includes about 10–15 key derived products. Run it in batches of about 10 per PR so each batch is easy to review.
- **After that:** use `/find-new-missions` to build candidate lists from CEOS MIM, OSCAR, eoPortal, agency and commercial mission lists, airborne program lists, and drone dataset lists. Add entries in reviewed batches, spreading the review across colleagues.
- **Scope edges (my call):** weather and atmospheric missions are included only when they supply a variable ecologists use directly (e.g. land surface temperature, precipitation). Declassified historical imagery (e.g. Corona) is included because it shows past habitat change.

## Phase 2 (later)
- A Python CLI (`rsdb`) on the Claude Agent SDK that reads the same `agent/prompts`.
- A monthly scheduled GitHub Action that runs the staleness check and opens PRs or issues.

## Calls I made (user to check)
- One YAML file per entry rather than one spreadsheet or SQLite, so diffs stay reviewable and colleagues' edits don't collide. There are two schemas: `schema/mission.schema.json` and `schema/product.schema.json`.
- The mission-entry unit rules, per-product search tags, normalized levels, provenance tiers, and scope edges described above.
- `/add-mission` also creates or links that mission's product entries. A separate `/add-product <name>` covers derived and multi-source maps.
- Repo location: `~/Documents/rs-biodiversity-db`. The design doc is saved at `docs/superpowers/specs/2026-12-02-rs-biodiversity-db-design.md`, and the implementation plan is written next with the writing-plans skill.
- Licences: MIT for the code, CC-BY 4.0 for the data.
- Drones: cover notable programs, open datasets, and sensor categories, not every commercial drone model.
- Data levels: record the provider's label alongside a normalized NASA-style level.

## Left to the builder
- Static-site tooling, the CSV flattening layout, the exact staleness threshold, and repo layout details beyond the paths named here.

## Verification
- The schema validates against hand-written fixtures for GEDI, Sentinel-2, PlanetScope, NEON AOP, and one decommissioned mission (e.g. ICESat).
- A pilot run: `/add-mission` on 5 test missions, with a human checking every fact against its source and rating readability with 1–2 ecologist colleagues.
- CI rejects a deliberately invalid file. Exports and site build from the pilot data.
