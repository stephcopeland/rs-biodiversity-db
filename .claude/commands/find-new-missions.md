---
description: Discovery-only sweep for candidate missions/products not yet in the database
---

Run a discovery-only sweep for missions and products relevant to wildlife
remote sensing, optionally filtered to category **`$ARGUMENTS`** (e.g.
"lidar", "radar", "thermal", "commercial"), and report candidate names for
the user to act on.

**This command must not write any files.** Do not create, edit, or stage
anything in `data/missions/`, `data/products/`, or anywhere else, and do not
run `scripts/validate.py` or open a PR. Its only output is a report in the
conversation.

## 1. Research

Apply the research approach of `agent/prompts/gather.md` (same source
hierarchy, same "cite everything" discipline), but instead of building a
single sourced-facts list for one named target, sweep across catalogues and
lists looking for candidates:

- **CEOS Missions, Instruments and Measurements (MIM) database**
- **WMO OSCAR** (Observing Systems Capability Analysis and Review Tool)
- **eoPortal** (ESA's directory of Earth observation missions)
- **Space agency mission listings** (NASA, ESA, JAXA, CNES, ISRO, etc.)
- **Commercial Earth observation providers** (e.g. Planet, Maxar, ICEYE,
  Capella Space, BlackSky) and their product catalogues

If `$ARGUMENTS` names a category, restrict the sweep to missions/products
plausibly matching that category; otherwise sweep broadly.

For each candidate found, apply the same biodiversity-relevance filter
`gather.md` and `agent/style-guide.md`'s `wildlife_proxies` section imply:
does the mission or product measure something usable as a wildlife or
habitat proxy (habitat structure, vegetation condition, land cover change,
human disturbance, environmental conditions, connectivity, or direct
detection)? Discard candidates with no plausible ecological use.

## 2. Filter against existing entries

List every file already present in `data/missions/` (by `id` and `name`,
reading each file's frontmatter fields, not just the filename) and exclude
any candidate that already has an entry there. A candidate whose *mission*
already exists but whose *product* doesn't (e.g. a new product derived from
an already-tracked mission) should still be reported — note it as "new
product for existing mission `<id>`".

## 3. Report

Present a list of candidate names not already present in `data/missions/`.
For each candidate, give: name, provider, one-line reason it's biodiversity-
relevant, and the source(s) that support including it. Do not draft YAML,
do not assign an `id`, and do not run any of the `gather`/`extract`/
`translate`/`verify` pipeline beyond this research step — leave the user to
pick candidates and run `/add-mission <name>` on each one they choose. For a
candidate noted as "new product for existing mission `<id>`" (a derived or
multi-source product rather than a mission in its own right — e.g. a map
product that combines several missions), tell the user to run
`/add-product <name>` instead, since `/add-mission` only ever produces a new
mission entry.
