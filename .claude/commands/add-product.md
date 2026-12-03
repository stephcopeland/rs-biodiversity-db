---
description: Research and add a new product entry for an existing mission (or a derived/multi-source product) to the database
---

Research and add a new **product-only** entry for **`$ARGUMENTS`** to the
remote-sensing-for-wildlife database, by running the same gather → extract →
translate → verify pipeline `/add-mission` uses (verify in a separate, fresh
subagent), link it into its source mission(s), and then open a PR.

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

Follow these three prompt files in order, feeding each step's output to the
next exactly as each file's own "Input"/"Output" sections describe. Read each
file before executing its step — do not rely on a paraphrase of it.

1. `agent/prompts/gather.md` — research `$ARGUMENTS` as a product. Per that
   file's "What to record" section, make sure the gathered facts identify
   which mission(s) it derives from (`source_missions`) — a derived or
   multi-source product typically cites two or more.
2. `agent/prompts/extract.md` — map the raw facts onto
   `schema/product.schema.json` only (this command never produces a mission
   entry). As `extract.md` says, leave `review_status` unset at this
   stage — it is set in step 4 below, only after independent verification.
3. `agent/prompts/translate.md` — rewrite the free-text fields into plain
   language per `agent/style-guide.md`.

The result is one translated draft product YAML.

## 2. Confirm every source mission already exists

`extract.md` invents the `source_missions` ids from scratch, so a mission
that's already tracked under a different slug than the one it just guessed
(e.g. it wrote `landsat-7` when the real file is
`data/missions/landsat-7-etm.yaml`) would otherwise look falsely "missing."
Before checking existence, resolve each id in the draft's `source_missions`
against every file already in `data/missions/` by its `id` field (an exact
slug match), its `name` field, and its `aliases` field if it has one (a
close match on the mission's actual name or a known alternate name) — not
filename text alone, the same approach `find-new-missions.md`'s step 2 takes
for `id`/`name`. If a source mission resolves to an existing file under
a different id than the draft guessed, rewrite that entry in
`source_missions` to the file's real `id`, and note the correction in the PR
body (step 7) so the reviewer sees it was resolved, not silently dropped.
If more than one existing mission plausibly matches and it's genuinely
unclear which one is meant, don't guess — ask the user to confirm which
mission before continuing.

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

Use your subagent-dispatch tool to launch a **new** agent with no access to
this conversation. Give it **only**:

- the translated draft product YAML (which includes its `sources` list of
  `{id, url, title, accessed}` entries), and
- an instruction to read and follow `agent/prompts/verify.md` (and the
  `agent/style-guide.md` evidence rules it references) and return the
  unmodified draft plus its flagged-fields list.

Do **not** pass it the gather notes, the raw-facts list, the extract or
translate reasoning, or your own summary of what the sources say. A suitable
prompt is:

> Read `agent/prompts/verify.md` and follow it exactly. Here is the draft
> YAML entry to verify (its `sources` list is included). Re-open every
> source URL yourself. Do not edit any field value. Return the flagged-fields
> list in the format `verify.md` specifies, or say explicitly "No flags —
> all cited facts confirmed against their sources."
>
> ```yaml
> <the translated draft product YAML>
> ```

Keep the verify subagent's flagged-fields list verbatim for the PR in step 7.
If it edited field values anyway, discard its edits and use your translated
draft unchanged.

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
(lowercase kebab-case slug) as the filename stem.

## 5. Link the new product into its source mission(s)

For **every** id in the new product's `source_missions`, open
`data/missions/<id>.yaml` and add the new product's id to that mission's
`products` array if it is not already present. Create the `products` array
if the mission file doesn't have one yet. Append the id rather than
reordering or otherwise reformatting the rest of the file — this is a small,
reviewable edit to an existing entry, not a rewrite of it. Change nothing
else in the mission file: in particular, leave its `last_verified`,
`verified_by`, and `review_status` exactly as they were — this product's
verification does not re-verify the mission's own content.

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
PR.

## 7. Open a PR

Once validation passes:

```bash
git checkout -b add-product/<id>
git add data/products/<id>.yaml
git add data/missions/<source-mission-id-1>.yaml   # one `git add` per mission file touched in step 5
git commit -m "feat: add <name> product entry"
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
