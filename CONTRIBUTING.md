# Contributing

This project is built so that a colleague who is comfortable with git,
GitHub, and the command line — but not necessarily a remote-sensing or
software expert — can add or refresh entries using
[Claude Code](https://docs.claude.com/en/docs/claude-code) and get a
reviewable pull request out of it. You don't write YAML by hand or need to
know the schema in detail; the agent does that, and `scripts/validate.py`
checks its work.

## Prerequisites

- **Python 3.11+**
- **[Claude Code](https://docs.claude.com/en/docs/claude-code)**, to run the
  `/add-mission`, `/add-product`, `/update-mission`, `/find-new-missions`, and
  `/refresh-stale` commands described below.
- **[GitHub CLI (`gh`)](https://cli.github.com/)**, installed and
  authenticated (`gh auth login`). The commands use `gh pr create` to open
  pull requests.
- Write access to a fork or branch of this repository, and `git` configured
  with your name/email.

## 1. Install

Clone the repository, then install the Python dependencies (a virtual
environment is recommended but not required):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` installs `PyYAML`, `jsonschema`, `pandas`, `openpyxl`, and
`pytest` — everything `scripts/validate.py`, `scripts/export.py`, and
`scripts/build_site.py` need.

## 2. Validate locally

Before pushing any change to `data/missions/` or `data/products/`, run the
validator:

```bash
python scripts/validate.py
```

It checks every mission/product YAML file against
`schema/mission.schema.json` / `schema/product.schema.json`, confirms each
entry's `id` matches its filename, checks that every
`wildlife_proxies`/`measurement_categories`/`sensor_types` tag is a real key
in `schema/vocab.yaml`, checks that cross-references between missions and
products resolve (a mission's `products` list and a product's
`source_missions` list), and checks `id` uniqueness. It exits non-zero and
prints every error found if anything fails, and exits 0 with a success
message if everything passes. The same check runs automatically in CI on
every pull request (`.github/workflows/validate.yml`), so a PR that doesn't
pass `validate.py` locally won't pass CI either.

You can optionally preview the generated exports and site locally too:

```bash
python scripts/export.py --out-dir exports        # writes exports/*.csv and .xlsx
python scripts/build_site.py --out-dir site/dist   # writes the static site
```

To look at the built site, serve the `site/dist` directory with a local web
server rather than double-clicking `site/dist/index.html`:

```bash
python -m http.server --directory site/dist   # then open http://localhost:8000
```

Opening `index.html` directly from disk (a `file://` address) does not work:
browsers block the page from loading its `data.json` that way, so the table
would stay empty (the page shows an error message explaining this).

Neither of these is required before opening a PR — they're just useful if
you want to see what your change will look like once published.

## 3. Adding a new mission or product: `/add-mission`

In Claude Code, from the repository root, run:

```
/add-mission <name or URL>
```

for example `/add-mission Sentinel-2` or `/add-mission https://www.nasa.gov/mission/some-new-mission`.
If you run `/add-mission` with no argument, it will ask you which
mission/product to research first.

This runs a four-step research pipeline (`agent/prompts/gather.md` →
`extract.md` → `translate.md` → `verify.md`): it researches the source and
collects cited facts, maps them onto the mission or product schema using the
controlled vocabulary, rewrites the free-text fields into plain language,
and then hands the draft to a separate, fresh verifier subagent (one that
never saw the research conversation) which re-checks every cited claim and
flags anything it can't confirm. It then writes `data/missions/<id>.yaml` (and
`data/products/<id>.yaml` for any product entries that come with it) and
runs `python scripts/validate.py` itself, fixing anything it can and
re-running until it passes clean.

If validation turns up an error that can't be resolved without inventing
data (e.g. a required field has no sourced value), the command stops and
reports the unresolved error to you instead of opening a PR — it won't
silently guess. If that happens, you'll need to either supply the missing
fact yourself or decide the field should stay `"unknown"`/`null`.

Once validation passes, it opens a pull request for you (`git checkout -b
add-mission/<id>`, commit, push, `gh pr create`). The PR body summarizes
what was added and lists every field the verify step flagged for your
attention — or says explicitly that nothing was flagged. Entries are marked
`review_status: agent-verified` once the verifier subagent has checked them;
flagged fields don't block the PR, but they are listed prominently in it for
you to resolve.

## 4. Adding a product for an existing mission: `/add-product`

`/add-mission` always produces a *new* mission entry (plus any of that
mission's own products). Use `/add-product` instead whenever the product's
source mission(s) are already in `data/missions/` — that covers both a
derived/multi-source product that isn't any single mission's own output
(e.g. Hansen Global Forest Change, ESA WorldCover, Harmonized Landsat
Sentinel-2, a GEDI+Landsat canopy height map) and a new product of a mission
that's already tracked (e.g. a newly released processing level for a
mission already in the database). Run:

```
/add-product <name or URL>
```

for example `/add-product Hansen Global Forest Change`. This runs the same
four-step pipeline as `/add-mission` (gather → extract → translate → a
separate, fresh verifier subagent), but only ever produces a product entry —
never a new mission entry.

Every product has to derive from mission(s) already in the database: the
command resolves each id in the draft's `source_missions` against the
`id`, `name`, and `aliases` of every file in `data/missions/` (so a mission
tracked under a different slug than the draft guessed still resolves
correctly), and only if a mission genuinely isn't there does it stop and
tell you to run `/add-mission <name>` for it first — it doesn't invent a
mission or silently drop the missing id. After writing the product entry,
the command also edits every one of its source missions'
`data/missions/<id>.yaml` files to add the new product's id to that
mission's `products` list — a small, reviewable addition to an existing
file, not a rewrite of it, and leaving everything else in that file
untouched — and then validates everything together.
`scripts/validate.py` checks this link holds in both directions, so a
skipped or incomplete edit won't pass silently.

The PR it opens includes both the new product file and every mission file it
edited, with the same flagged-fields and `review_status: agent-verified`
reporting as `/add-mission`.

## 5. Refreshing an existing entry: `/update-mission`

```
/update-mission <mission-id>
```

`<mission-id>` is the filename stem under `data/missions/` (e.g. `sentinel-2`
for `data/missions/sentinel-2.yaml`). If you run it with no argument, it
asks you for the id first.

This re-reads the current entry (and every product it links to), re-gathers
facts from its existing sources plus anything new, updates fields like
`status`, `products`, processing level, `access`, and (on each product)
`availability`/`limitations` where the new facts confirm a change,
re-verifies every field against sources, bumps
`last_verified`/`verified_by`, and validates — the same escape hatch as
`/add-mission` applies if validation can't pass without fabricating data.
It then opens a PR with a diff summary: which fields changed and why, citing
the source for each change, plus anything flagged for your attention. If
nothing but `last_verified` changed, the PR says so.

## 6. Finding new candidates: `/find-new-missions`

```
/find-new-missions
```

or, to narrow the sweep, `/find-new-missions lidar` (or `radar`, `thermal`,
`commercial`, etc.).

This is discovery-only: it sweeps catalogues (CEOS MIM, WMO OSCAR, eoPortal,
space agency listings, commercial EO providers) for biodiversity-relevant
missions/products not already in `data/missions/`, and reports a list of
candidates with provider, a one-line reason each is relevant, and sources —
directly in the conversation. **It never writes files, runs
`scripts/validate.py`, or opens a PR.** Review the list and run
`/add-mission <name>` yourself on whichever candidates you want added — or,
for a candidate flagged as "new product for existing mission", run
`/add-product <name>` instead.

## 7. Keeping the database current: `/refresh-stale`

```
/refresh-stale
```

This scans every file in `data/missions/` and `data/products/` for entries
that are stale — `last_verified` more than 12 months old, or a `planned`
mission whose `start_date` has already passed — and presents the list for
you to confirm. You can confirm all, some, or none of them; nothing is
refreshed without your confirmation. Each entry you confirm is then
refreshed using the same steps as `/update-mission`, and a PR is opened per
entry (or one combined PR for everything confirmed in the run, if you
prefer) listing what changed and why for each.

## 8. Adding several entries at once, and resuming after a token cutoff: `/run-batch`

If you're adding a batch of entries at once (the ~50-entry first release, or
any later round of additions), list them in a YAML file under `batches/`
(see `batches/batch-1.yaml` for the shape: one `{name, kind}` per entry,
plus `depends_on: [<mission name>]` on a product that derives from a
mission earlier in the same file) and run:

```
/run-batch batches/<your-batch-file>.yaml
```

This runs the same gather → extract → translate → verify pipeline as
`/add-mission`/`/add-product`, one entry at a time, committing each entry to
the current branch as soon as it validates, and opens a single PR once the
whole batch is done.

**If an API token allotment runs out partway through a batch** (or the run
is interrupted for any other reason), nothing is lost beyond the one step
in progress when it stopped. `/run-batch`, `/add-mission`, `/add-product`,
`/update-mission`, and `/refresh-stale` all checkpoint their progress to
`work/batch-state.yaml` after every pipeline step (gather, extract,
translate, verify), and every entry already committed to the branch stays
committed. Once your token allotment has refilled, just run the exact same
command again:

```
/run-batch batches/<your-batch-file>.yaml
```

It re-reads `work/batch-state.yaml`, skips every step that already finished
(it checks the actual files in `work/`, not just what the ledger claims, so
a step that was cut off mid-write gets redone rather than silently treated
as done), and continues from there — including the PR step, if every entry
had already been committed when the cutoff happened.

The pipeline's four research steps also run on different models to control
cost: gathering and translating run on a mid-tier model, the mechanical
schema-mapping step runs on the cheapest available model, and the
orchestrating command itself (the one reading this file's instructions and
dispatching the others) also runs on the cheapest model, since it does no
research of its own. Only the independent verifier and the `/find-new-missions`
research sweep need a model capable enough to judge sources on their own.
You can check or change which model each step uses in `.claude/agents/*.md`
(the `model:` field) and each command's own frontmatter.

`python scripts/batch_state.py status` shows you where every entry in the
current `work/batch-state.yaml` currently stands, if you want to check
progress without waiting for `/run-batch` to report it.

## Reviewing the diff before merging

Whichever command you ran, review the PR it opens like any other:

- Read the diff of each changed/added YAML file — it's plain text, so you
  don't need any special tooling.
- Check the PR body for flagged fields (claims the verify step couldn't
  confirm against its sources) and decide whether they need a fix before
  merging, or a follow-up.
- Confirm `python scripts/validate.py` passed — CI runs it automatically on
  the PR, and you can also run it locally against the branch.
- Spot-check a source link or two yourself if a claim looks surprising.

Once you're satisfied, merge the PR as you would any other. Merging to
`main` triggers the `Publish` workflow, which re-validates, regenerates the
CSV/Excel exports, rebuilds the static site, and deploys it to GitHub Pages.
