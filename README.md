# rs-biodiversity-db

An open source, plain-language database of remote sensing sources for
wildlife biodiversity research.

Ecologists and wildlife biologists rarely look past Landsat and MODIS, even
though dozens of other spaceborne, airborne, and drone sources carry data
relevant to their work. Part of the reason is that the existing mission
catalogues (CEOS MIM, WMO OSCAR, eoPortal) are written for remote-sensing
engineers — full of jargon and instrument specs, with no indication of what a
sensor actually tells you about habitat or wildlife.

This repository builds a plain-language alternative: one entry per mission,
sensor, airborne program, drone program, or data product, describing what it
can tell an ecologist — including the proxies wildlife researchers care
about (habitat structure, environmental conditions, human disturbance, and
connectivity) — alongside the practical details: dates, coverage, revisit
interval, spatial resolution, how to access it, file format, whether it's
free/public or commercial, known limitations (e.g. geolocation error that
needs correcting), and how far processed the data is. Every entry links back
to its sources and records when it was last checked.

A companion research agent, built as a set of [Claude
Code](https://docs.claude.com/en/docs/claude-code) commands, helps
contributors add new entries and keep existing ones current as the field
changes. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to run it.

## What's in this repository

- **`data/missions/`** and **`data/products/`** — one YAML file per mission
  and per data product, each validated against the schemas below.
- **`schema/mission.schema.json`** and **`schema/product.schema.json`** —
  the JSON Schemas every entry must satisfy.
- **`schema/vocab.yaml`** — the controlled vocabularies (wildlife proxies,
  measurement categories, sensor types, etc.) entries draw their tags from.
- **`docs/glossary.md`** and **`docs/processing-levels.md`** — plain-language
  background on remote-sensing jargon and processing-level conventions used
  throughout the database.
- **`scripts/`** — `validate.py` (schema and cross-reference validation),
  `export.py` (generates CSV/Excel from the YAML data), `build_site.py`
  (generates the static browsable site), `batch_state.py` (tracks per-entry
  pipeline progress so a research run can resume after an interruption),
  and `list_entries.py`/`find_stale.py`/`link_product.py` (token-free
  lookups the research agent uses instead of re-reading `data/` itself).
- **`site/`** — the static site's source (`site/src/`) and, once built, its
  output (`site/dist/`, not checked in).
- **`agent/`** — the prompts and style guide the Claude Code commands follow
  when researching, drafting, and verifying entries.
- **`.claude/agents/`** — the four model-tiered subagents
  (`rs-gatherer`, `rs-extractor`, `rs-translator`, `rs-verifier`) that run
  the research pipeline's steps, each on the cheapest model suited to it.
- **`.claude/commands/`** — the six Claude Code slash commands
  (`/add-mission`, `/add-product`, `/update-mission`, `/find-new-missions`,
  `/refresh-stale`, `/run-batch`) that drive the research workflow.
- **`batches/`** — batch files listing several entries to add in one
  `/run-batch` run, e.g. toward the ~50-entry first release.
- **`.github/workflows/`** — CI that validates every pull request and, on
  merge to `main`, exports and publishes the site to GitHub Pages.

## How to browse the data

You don't need to clone this repository or write any code to browse the
database. Once this repository has been pushed to GitHub with the `Publish`
workflow enabled (Settings → Pages → source: GitHub Actions), every merge to
`main` automatically:

- builds a searchable static site and publishes it to GitHub Pages, at a URL
  of the form `https://<org>.github.io/<repo>/`; and
- regenerates `missions.csv`, `products.csv`, and
  `rs_biodiversity_db.xlsx` and makes them available alongside the site, for
  anyone who prefers a spreadsheet.

Until the repository has been published and that workflow has run at least
once, neither the live site nor the spreadsheets exist yet. In the meantime,
you can read any entry directly as YAML under `data/missions/` and
`data/products/`, or generate the site/spreadsheets yourself locally — see
[CONTRIBUTING.md](CONTRIBUTING.md) for how.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add a mission, refresh an
existing entry, or find new candidates to add, using the Claude Code
commands in this repository.

## Licensing

- **Software** (scripts, schemas, site, and agent tooling) is licensed under
  the MIT License — see [LICENSE](LICENSE).
- **Database content** (the mission and product records under `data/`, and
  the exports generated from them) is licensed under [Creative Commons
  Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
  — see [DATA_LICENSE](DATA_LICENSE). You're free to share and adapt it for
  any purpose, including commercially, as long as you give appropriate
  credit.
