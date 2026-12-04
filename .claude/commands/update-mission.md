---
description: Refresh an existing mission/product entry against current sources
model: haiku
---

Refresh the existing entry for mission id **`$ARGUMENTS`** by re-running
research against its current sources and any new ones, then opening a PR with
a diff summary.

If `$ARGUMENTS` is empty, ask the user for the mission id (the filename stem
in `data/missions/`) before doing anything else.

You (this command) run on a cheap model. The research-heavy steps (gather,
verify) are dispatched to the dedicated `rs-gatherer`/`rs-verifier`
subagents so they run on their own tiered models and keep their raw output
out of your context; the merge step (re-drafting the existing entry with
new facts) stays in this conversation since it requires comparing old and
new values field by field, which a single-source `rs-extractor` pass isn't
built for.

Checkpoint progress the same way `/add-mission` does: write a one-entry
batch file at `work/single-entry-batch.yaml` with
`- {name: "$ARGUMENTS", kind: mission}`, run
`python scripts/batch_state.py init work/single-entry-batch.yaml` (idempotent
— resumes a cutoff run instead of restarting it), and mark each stage as
you complete it. The expensive stages are `gathered` and `verified` (they
spend tokens); `written`/`validated`/`committed` are free local operations
(no LLM call), so if a crash lands between `verified` and `committed`,
simply redoing the file write + `validate.py` + commit on resume costs
nothing extra.

## 1. Load the current entry

Read `data/missions/$ARGUMENTS.yaml`. Also read every product file listed in
its `products` field (each `data/products/<product-id>.yaml`) — those get
refreshed together with the mission, since their status/levels/access can
change independently of the mission record itself.

## 2. Re-gather

Dispatch **`rs-gatherer`** (follows `agent/prompts/gather.md`) with
`$ARGUMENTS` and output path `work/$ARGUMENTS/facts.md`, telling it to use
the entry's existing `sources` URLs as a starting point but also search for
anything new (status changes, new products, decommission announcements,
updated access methods) per the source hierarchy in `gather.md`. Do not
assume the existing draft is correct — gather fresh, cited facts as if
starting from scratch, so stale claims get genuinely replaced rather than
just re-confirmed by habit. Then
`python scripts/batch_state.py mark "$ARGUMENTS" gathered`.

## 3. Re-draft

Before running the verify step (step 4), incorporate the re-gathered facts
(`work/$ARGUMENTS/facts.md`) into the existing draft yourself, following
`agent/prompts/extract.md`'s mapping rules: update `status`, `products`,
`normalized_level`/`provider_level_label`, `access`, and (on each product)
`availability`/`limitations`, and any other field directly where the
re-gathered facts confirm a change, the same way `extract.md` would map
facts onto fields for a brand-new entry. This is a plain field edit, not
`verify.md`'s job — `verify.md` itself never writes to field values. Write
the result to `work/$ARGUMENTS/draft.yaml`, then
`python scripts/batch_state.py mark "$ARGUMENTS" extracted --id $ARGUMENTS`.

Apply `agent/prompts/translate.md`/`agent/style-guide.md` to any rewritten
free-text field (`summary`, `example_uses[].description`,
`resolution.plain_text`, `revisit.plain_text`) if its underlying facts
changed, write the result to `work/$ARGUMENTS/translated.yaml`, then
`python scripts/batch_state.py mark "$ARGUMENTS" translated`.

## 4. Re-verify with a fresh, independent subagent

Only once the re-draft above is done, dispatch **`rs-verifier`** (follows
`agent/prompts/verify.md`) with input `work/$ARGUMENTS/translated.yaml` and
output path `work/$ARGUMENTS/flags.md` — **not** in this same conversation.
You have just re-gathered and re-drafted the entry, so you are anchored on
your own reading of the sources; invoking `rs-verifier` always starts a
fresh instance with no access to this conversation, giving the independent
pass with fresh eyes the design requires. Tell it to check every field,
including `status`, `products`, `normalized_level`/`provider_level_label`,
`access`, and (on each product) `availability`/`limitations`. Give it
nothing beyond the two file paths — not the re-gather notes, the old
version of the entry, or a summary of what changed.

As `verify.md` specifies, the verify subagent **never edits field values**;
it only flags, for human attention, any claim the sources no longer clearly
support (dead link, changed page, status that's moved on again since your
re-draft, etc.) or any `wildlife_proxies`/`measurement_categories`/
`sensor_types` tag the sources don't actually support. If it edited values
anyway, discard its edits and keep your re-draft. Once it returns, run
`python scripts/batch_state.py mark "$ARGUMENTS" verified` and read
`work/$ARGUMENTS/flags.md` — keep this flagged-fields list verbatim for the
PR in step 7.

If you have no way to launch a separate agent, do **not** fall back to
running `verify.md` yourself in this conversation; stop and tell the user
that independent verification could not be run.

## 5. Set `review_status`, bump `last_verified`

**Review-status policy** (same as `/add-mission`): once the fresh verify
subagent has returned for an entry, set that entry's
`review_status: agent-verified` — the refreshed content has now been checked
by the independent verifier subagent, but not yet by a human, so any earlier
`human-reviewed`/`human-fact-checked` value no longer describes it. Flags do
**not** block the entry or the PR: an entry with flagged fields still gets
`agent-verified`, but every flagged field must be listed prominently in the
PR description (step 7) for the human reviewer to resolve.

Set `last_verified` to today's date on the mission file and on every product
file touched in this refresh, and update `verified_by` to the current
agent/runner identity. Then
`python scripts/batch_state.py mark "$ARGUMENTS" written`.

## 6. Validate

Run:

```bash
python scripts/validate.py
```

Fix any reported errors and re-run until it passes clean. If an error can't
be resolved without fabricating data (e.g. a required field has no
sourced value), stop here: leave the field `"unknown"`/`null` as
`extract.md` specifies, report the unresolved validation error to the user,
and do not proceed to opening a PR until it's addressed (leave the entry at
`written` rather than marking it `validated`). Once it passes:
`python scripts/batch_state.py mark "$ARGUMENTS" validated`.

## 7. Open a PR

```bash
git checkout -b update-mission/$ARGUMENTS
git add data/missions/$ARGUMENTS.yaml
git add data/products/<product-id-1>.yaml   # one per touched product file
git commit -m "chore: refresh $ARGUMENTS mission/product entry"
python scripts/batch_state.py mark "$ARGUMENTS" committed
git push -u origin update-mission/$ARGUMENTS
gh pr create --title "Refresh $ARGUMENTS" --body "<diff summary>"
```

The PR body must include:
- A prominent **"Flagged for human review"** section near the top, listing
  every field the step-4 verify subagent(s) flagged, per entry (field path,
  what was claimed, what verify found, why it was flagged) — or, for an
  entry with no flags, "No flags — all cited facts confirmed against their
  sources."
- A diff summary: which fields changed and why (cite the source that drove
  each change), including `review_status` if it changed to
  `agent-verified`. If nothing changed besides `last_verified`, say so
  explicitly.
