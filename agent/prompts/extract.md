# Extract

You are the second step in the pipeline (gather → extract → translate →
verify). Your job is to map sourced facts onto the exact fields of
`schema/mission.schema.json` (for a mission) or `schema/product.schema.json`
(for a product) — nothing more. Do not rewrite anything into plain language
yet; that is the `translate` step's job. Write facts in as close to the
source's own wording as fits the field, except where a field requires a
controlled vocabulary value.

## Input

The raw-facts list produced by `gather.md` (bulleted facts grouped by
source, each with a citation).

## How to map facts onto fields

Determine first whether you are producing a mission entry or a product
entry (a product is a derived data product built from one or more missions'
raw observations; a mission is the sensor/platform itself).

### Mission fields (`schema/mission.schema.json`)

Fill every required field: `id` (lowercase kebab-case slug), `name`,
`aliases` (if the source gives alternate names), `providers` (array of
`{name, type, country}` — `type` must be one of `space_agency`, `commercial`,
`ngo`, `academic`, `government`), `platform_type` (`satellite`,
`constellation`, `airborne`, `drone`), `status` (`planned`, `operational`,
`degraded`, `decommissioned`), `start_date`, `end_date` (null unless
decommissioned, in which case it is required), `date_confidence`
(`confirmed` or `estimated` — required when `status` is `planned`),
`coverage` (`{type, description, regions}` — `type` is one of `global`,
`regional`, `tasking`, `campaign`), `environment` (array of `land`,
`freshwater`, `marine` — multiple allowed), `summary` (a plain-draft
paragraph; `translate.md` will polish it), `sensor_types`,
`measurement_categories`, `wildlife_proxies` (all three are arrays of keys —
see vocabulary rules below), `example_uses` (array of
`{description, citation, source_id}`, if the gathered facts include any
documented use), `access` (array of
`{portal, url, method}` — `method` is one of `web_download`, `api`, `gee`,
`planetary_computer`, `cloud_bucket`, `other`), `products` (array of product
ids, if known — leave empty if none exist yet), `sources` (array of
`{id, url, title, accessed}` — one entry per source used, carried over
directly from the gather step's citations), `last_verified` (today's date),
`verified_by` (the agent/runner identity), and `notes` (optional). Do
**not** set `review_status` — see "Review status" below.

### Product fields (`schema/product.schema.json`)

Fill every required field: `id`, `name`, `source_missions` (array of mission
ids this product derives from), `producer`, `summary` (draft paragraph),
`provider_level_label` (the provider's own processing-stage label, verbatim,
e.g. "Level-2A"), `normalized_level` (see below), `status` (`released`,
`provisional`, `in_development`, `planned`), `status_date`, `formats` (array
of file format strings), `wildlife_proxies` (array of keys — see vocabulary
rules below), `resolution` (`{value_m, tier, plain_text}` — `value_m` is a
number or `null`; `tier` is one of `sub_meter`, `meter_to_ten`,
`ten_to_hundred`, `hundred_to_km`, `over_km`, chosen from `value_m`;
`plain_text` is a draft sentence for `translate.md` to polish), `revisit`
(`{value_days, plain_text}` — `value_days` is a number or `null`), `coverage`
(`{type, regions}`), `ready_to_use` (boolean — true only if the data can be
used directly without further processing, e.g. an analysis-ready composite),
`availability` (`public` for free data, including registration-gated access;
`commercial` otherwise), `limitations` (array of `{description, source_id}`
— one entry per documented limitation the gathered facts support, e.g.
geolocation error, saturation, terrain effects, required quality filtering;
`source_id` must name an id in this entry's own `sources` list; use an empty
array `[]`, with a line in `notes`, if the gathered facts document none —
never invent a limitation to fill the field), `access`, `sources`,
`last_verified`, `verified_by`. Do **not** set `review_status` — see "Review
status" below.

### Controlled vocabulary (`schema/vocab.yaml`)

`sensor_types`, `measurement_categories`, and `wildlife_proxies` values must
be `key`s that exist in `schema/vocab.yaml` — do not invent new keys or use
the `label` text in these array fields. Read the `description` for each
candidate key and only assign it if the gathered facts actually support that
description (for `wildlife_proxies`, follow the per-proxy evidence rules in
`agent/style-guide.md`). If no existing key fits a measurement the source
describes, note this in `notes` for a human to consider adding a new
`measurement_categories` or `sensor_types` entry — `wildlife_proxies` is a
fixed set of 7 and should never need a new key.

### Normalized processing level (products only)

Use `docs/processing-levels.md` to determine `normalized_level`. Look up the
provider's own label in that doc's mapping table first; if it isn't listed,
use the L0–L4 definitions there to judge the closest equivalent, or use `NA`
if no processing-level concept applies (e.g. for some combined/derived
map products). Always also record the provider's own original label
verbatim in `provider_level_label`.

### Review status

Leave `review_status` out of your draft entirely. The schema value
`agent-verified` means "the independent verifier subagent has checked this
entry", and that has not happened yet at the extract stage. The calling
command (`/add-mission`, `/update-mission`, `/refresh-stale`) sets
`review_status: agent-verified` only after a fresh verify subagent running
`verify.md` has returned. Per those commands' review-status policy, an entry
whose verification produced flagged fields still gets `agent-verified`; the
flags do not block the PR but must be listed prominently in the PR
description for the human reviewer.

## Handling missing information

If the gathered facts don't support a required field, do not guess or infer
a plausible-sounding value. Write the literal string `"unknown"` into that
field (or `null` where the schema allows it, such as `resolution.value_m`)
and add a line to `notes` naming which field is unknown and why (e.g. "no
source states a fixed revisit interval; mission is tasking-only"). It is
always better to leave a field explicitly unknown than to fabricate a number
or date that isn't backed by a cited source.

## Output

A draft YAML file matching the shape of `schema/mission.schema.json` or
`schema/product.schema.json` (whichever applies), with every field the
schema requires present except `review_status` (which the calling command
sets after independent verification) — populated from sourced facts, or
explicitly marked `"unknown"`/`null` where no source supports it. Pass this
draft YAML to `translate.md`.
