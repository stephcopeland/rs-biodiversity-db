---
description: Research and add a new product entry for an existing mission (or a derived/multi-source product) to the database
model: haiku
---

Research and add a new **product-only** entry for **`$ARGUMENTS`** to the
remote-sensing-for-wildlife database, by running the same gather → extract →
translate → verify pipeline `/add-mission` uses — each step dispatched to
its own model-tiered subagent defined in `.claude/agents/`
(`rs-gatherer`/`rs-extractor`/`rs-translator`/`rs-verifier`) — link it into
its source mission(s), and then open a PR.

You (this command) run on a cheap model and do no research yourself; the
subagents read and write `work/<slug>/{facts.md,draft.yaml,translated.yaml,
flags.md}` directly; you only check those files exist and pass paths
around. Checkpoint via `scripts/batch_state.py` exactly as `/add-mission`
does (see its step 0) — write a one-entry batch file at
`work/single-entry-batch.yaml` with `kind: product`, run `init`, and mark
each stage as it completes, so a token-allotment cutoff costs at most the
one in-flight step and re-running `/add-product $ARGUMENTS` resumes rather
than repeating finished work.

Use this command for any product whose source mission(s) are already in the
database (or should be, once you run `/add-mission` on a missing one first)
rather than a mission or sensor in its own right — this covers both a
derived/multi-source product that isn't any single mission's own output
(e.g. Hansen Global Forest Change, ESA WorldCover, Harmonized Landsat
Sentinel-2, a GEDI+Landsat canopy height map) and a new product of a
mission that's already tracked (e.g. a newly released processing level for
a mission already in `data/missions/`). If `$ARGUMENTS` is actually a
mission or sensor itself, not yet in the database at all, use `/add-mission`
instead — that command handles a new mission and any of its own products
together.

If `$ARGUMENTS` is empty, ask the user which product name (or candidate URL)
to research before doing anything else.

## 1. Run gather, extract, and translate

Write a one-entry batch file at `work/single-entry-batch.yaml` with
`- {name: "$ARGUMENTS", kind: product}`, then
`python scripts/batch_state.py init work/single-entry-batch.yaml` (idempotent
— preserves progress if this is a resume after a cutoff) and
`python scripts/batch_state.py next`. Advance through the reported stage
one at a time, dispatching the matching subagent and marking progress
after each, exactly as `/add-mission` step 1 does:

1. `pending` → dispatch **`rs-gatherer`** (follows `agent/prompts/gather.md`)
   with `$ARGUMENTS` and output path `work/<slug>/facts.md`; per that
   file's "What to record" section, the gathered facts must identify which
   mission(s) this derives from (`source_missions`) — a derived or
   multi-source product typically cites two or more. Then
   `python scripts/batch_state.py mark "$ARGUMENTS" gathered`.
2. `gathered` → dispatch **`rs-extractor`** (follows `agent/prompts/extract.md`)
   with input `work/<slug>/facts.md`, told explicitly this is a **product**,
   output path `work/<slug>/draft.yaml` — `extract.md` maps facts onto
   `schema/product.schema.json` only; this command never produces a mission
   entry, and leaves `review_status` unset (step 4 below sets it, only
   after independent verification). Then read just the draft's `id:` line
   and run `python scripts/batch_state.py mark "$ARGUMENTS" extracted --id <id>`.
3. `extracted` → dispatch **`rs-translator`** (follows `agent/prompts/translate.md`
   and `agent/style-guide.md`) with input `work/<slug>/draft.yaml`, output
   path `work/<slug>/translated.yaml`. Then
   `python scripts/batch_state.py mark "$ARGUMENTS" translated`.

Do not read `facts.md`/`draft.yaml`/`translated.yaml` yourself — the
subagents read and write them; you only pass paths. The result is one
translated draft product YAML.

## 2. Confirm every source mission already exists

`extract.md` invents the `source_missions` ids from scratch, so a mission
that's already tracked under a different slug than the one it just guessed
(e.g. it wrote `landsat-7` when the real file is
`data/missions/landsat-7-etm.yaml`) would otherwise look falsely "missing."
Before checking existence, resolve each id in the draft's `source_missions`
by running `python scripts/list_entries.py --resolve "<the guessed id or
name>" --kind missions` — it matches against every mission's `id` field (an
exact slug match), `name` field, and `aliases` (a close match on the
mission's actual name or a known alternate name), the same free,
token-free lookup `find-new-missions.md`'s step 2 uses, rather than reading
every file in `data/missions/` yourself. If a source mission resolves to an
existing file under a different id than the draft guessed, rewrite that
entry in `source_missions` to the file's real `id`, and note the correction
in the PR body (step 7) so the reviewer sees it was resolved, not silently
dropped. If more than one existing mission plausibly matches and it's
genuinely unclear which one is meant, don't guess — ask the user to confirm
which mission before continuing.

Only after that resolution pass, check that every remaining id in
`source_missions` has a matching `data/missions/<id>.yaml` file. A product
can only be linked into missions that are already in the database — this
command does not create mission entries.

If any `source_missions` id genuinely has no matching mission (by id, name,
or alias), **stop here** and tell the user which mission(s) are missing and
need `/add-mission <name>` run for them first, before this product can be
added. Do not invent a mission entry to work around a missing one, and do
not drop the missing id from `source_missions` just to make validation pass.

## 3. Verify with a fresh, independent subagent

The verify step must **not** run in this same conversation, for the same
reason `/add-mission` requires it: you just researched and wrote the draft,
so you are anchored on your own reading of the sources.

Dispatch **`rs-verifier`** (follows `agent/prompts/verify.md` and the
`agent/style-guide.md` evidence rules it references) with input
`work/<slug>/translated.yaml` and output path `work/<slug>/flags.md`.
Invoking this agent always starts a fresh instance with no access to this
conversation, which is exactly the independence `verify.md` requires — give
it nothing beyond the two file paths; do not pass it the gather notes, the
raw-facts list, the extract or translate reasoning, or your own summary of
what the sources say.

Once it returns, run `python scripts/batch_state.py mark "$ARGUMENTS" verified`
and read `work/<slug>/flags.md` — this flagged-fields list is what you keep
verbatim for the PR in step 7. If the verifier edited field values anyway,
discard its edits and use your translated draft unchanged.

If you have no way to launch a separate agent, do **not** fall back to
running `verify.md` yourself in this conversation and do not mark the entry
`agent-verified`; stop and tell the user that independent verification could
not be run.

## 4. Set `review_status` and write the product file

**Review-status policy** (same as `/add-mission`): `review_status:
agent-verified` means "the independent verifier subagent has checked it",
and is never set before that subagent has returned. Flags do **not** block
the entry or the PR: a draft with flagged fields still gets
`agent-verified`, but every flagged field must be listed prominently in the
PR description (step 7) so the human reviewer resolves it — this matches
`verify.md`'s "flag, don't fix" rule.

Write the file to `data/products/<id>.yaml`, using the `id` field
(lowercase kebab-case slug) as the filename stem. Then
`python scripts/batch_state.py mark "$ARGUMENTS" written`.

## 5. Link the new product into its source mission(s)

For **every** id in the new product's `source_missions`, run:

```bash
python scripts/link_product.py <product-id> <mission-id-1> [<mission-id-2> ...]
```

This appends the new product's id to each mission's `products` array
(creating the array if the mission file doesn't have one yet). Append the id rather than
reordering or otherwise reformatting the rest of the file — it's a small,
reviewable line-level edit, and it leaves `last_verified`, `verified_by`,
and `review_status` exactly as they were, since this product's
verification does not re-verify the mission's own content. See the
script's own docstring for exactly how it edits the file.

This keeps the `products` ↔ `source_missions` link bidirectional, the same
way `/add-mission` keeps it when a mission's own products are added
alongside it. `python scripts/validate.py` (step 6) checks this link holds
in both directions, so a skipped or incomplete edit here will not pass
validation silently.

## 6. Validate

Run:

```bash
python scripts/validate.py
```

This checks both the new product file and every mission file you just edited
in step 5 (confirming, among other things, that each edited mission's
`products` list and the new product's `source_missions` list agree). If it
reports any errors, fix them directly and re-run until it passes clean. Do
not silently invent data to satisfy validation — if a required field is only
satisfiable by a guess, leave it `"unknown"`/`null` as `extract.md`
specifies. If an error can't be resolved without fabricating data, stop here
and report the unresolved validation error to the user instead of opening a
PR (leave the entry at `written` in the ledger rather than marking it
`validated`). Once it passes:
`python scripts/batch_state.py mark "$ARGUMENTS" validated`.

## 7. Open a PR

```bash
git checkout -b add-product/<id>
git add data/products/<id>.yaml
git add data/missions/<source-mission-id-1>.yaml   # one `git add` per mission file touched in step 5
git commit -m "feat: add <name> product entry"
python scripts/batch_state.py mark "$ARGUMENTS" committed
git push -u origin add-product/<id>
gh pr create --title "Add <name>" --body "<summary>"
```

The PR body must summarize:
- What was added (product id, producer, source mission(s), one-line
  summary).
- Which mission file(s) were edited in step 5 and what changed in each (the
  new product id added to `products`).
- A prominent **"Flagged for human review"** section near the top, listing
  every field the step-3 verify subagent flagged (field path, what was
  claimed, what verify found, why it was flagged), or "No flags — all cited
  facts confirmed against their sources." if there were none.
- A note that the entry is `review_status: agent-verified` because an
  independent verifier subagent checked it, and that flagged fields still
  need a human decision before or after merge.
