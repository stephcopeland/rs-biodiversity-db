---
description: Run (or resume) a batch of /add-mission-equivalent pipelines from a batch file, checkpointing after every step so a token-allotment cutoff costs at most the one in-flight step
model: haiku
---

Run the batch defined in **`$ARGUMENTS`** (e.g. `batches/batch-1.yaml`)
through the full gather → extract → translate → verify → write → validate →
commit pipeline, one entry at a time, checkpointing progress to
`work/batch-state.yaml` after every step via `scripts/batch_state.py`. This
command is also how you **resume** a batch that got cut off partway —
running it again against the same batch file picks up exactly where the
ledger says it stopped; it does not restart finished entries.

If `$ARGUMENTS` is empty, ask the user which batch file to run.

You (the command/orchestrator) run on a cheap model and do no research
yourself. Your job is to read the ledger, dispatch the one subagent each
step needs, record the result, and move to the next step. Never read a
`facts.md`, `draft.yaml`, `translated.yaml`, or `flags.md` file yourself —
the subagents read and write them; you only check that they exist (via
`scripts/batch_state.py status`/`next`, which checks the filesystem for
you) and pass their paths around. Keeping research content out of your own
context is what lets this command run a 10-entry batch without filling up
the conversation.

## 0. Initialize or resume the ledger

```bash
python scripts/batch_state.py init $ARGUMENTS
python scripts/batch_state.py status
```

`init` is idempotent — if `work/batch-state.yaml` already has progress for
this batch (because a previous run of this same command got cut off), it
is preserved, not reset. `status` shows you where every entry currently
stands; report this to the user before continuing (e.g. "3 of 10 entries
already committed from a previous run, resuming with Sentinel-1 at
`translated`").

## 1. Loop: advance one entry one stage at a time

Repeat the following until `python scripts/batch_state.py next` reports
"nothing left to do":

```bash
python scripts/batch_state.py next
```

This prints the next entry that isn't `committed` and whose dependencies
(any mission(s) a product `depends_on`) are themselves already
`committed`, along with its current effective stage. Advance that one
entry by exactly one stage, per the table below, then mark it and loop
back to `next`. Work on **one entry at a time, one stage at a time** — do
not batch multiple stages or multiple entries into a single pass, since
the whole point of checkpointing is that a cutoff mid-batch loses at most
one step.

| Current stage | Action | Then run |
|---|---|---|
| `pending` | Dispatch **`rs-gatherer`** with the entry's `name` and output path `work/<slug>/facts.md`. | `python scripts/batch_state.py mark "<name>" gathered` |
| `gathered` | Dispatch **`rs-extractor`** with input `work/<slug>/facts.md`, whether it's a mission or product, and output path `work/<slug>/draft.yaml`. | Read just the `id:` line of the new `draft.yaml` (not the rest of the file) and run `python scripts/batch_state.py mark "<name>" extracted --id <id>` |
| `extracted` | Dispatch **`rs-translator`** with input `work/<slug>/draft.yaml` and output path `work/<slug>/translated.yaml`. | `python scripts/batch_state.py mark "<name>" translated` |
| `translated` | Dispatch **`rs-verifier`** with input `work/<slug>/translated.yaml` and output path `work/<slug>/flags.md`. This agent is already a fresh subagent with no access to this conversation (invoking it always starts a new one) — do not add anything to its prompt beyond the file paths. | `python scripts/batch_state.py mark "<name>" verified` |
| `verified` | Do steps 2–4 below for this one entry (write file, validate, commit). | `python scripts/batch_state.py mark "<name>" written` → `validated` → `committed`, in order, only after each one actually succeeds |

Each subagent dispatch is independent per entry, so if the user's harness
supports it, entries at the *same* stage with no dependency between them
may be dispatched in parallel (e.g. gathering for two different missions
at once). Never parallelize *across* stages for the same entry, and never
skip ahead of what `next` reports.

## 2. Write the entry file(s) ("written" stage)

Read `work/<slug>/translated.yaml` and `work/<slug>/flags.md` (the only
point in this command where you read a research artifact directly, since
writing the real file requires it) and write:

- `data/missions/<id>.yaml` for a mission, or
- `data/products/<id>.yaml` for a product — then, for every id in its
  `source_missions`, run
  `python scripts/link_product.py <product-id> <mission-id-1> [<mission-id-2> ...]`
  to append it into each source mission's `products` list (a small,
  reviewable edit, not a rewrite — see the script's own docstring).

Set `review_status: agent-verified` on the entry now that `rs-verifier`
has returned for it (per the same review-status policy as
`/add-mission`: flags never block this, but every flagged field from
`flags.md` must be carried into the PR body in step 5). Keep a short
running note per entry (id, one-line summary, flagged fields from
`flags.md`) for the final PR body — this note, not the full YAML, is what
should accumulate in your context across the batch.

## 3. Validate

```bash
python scripts/validate.py
```

If it reports an error against an entry you just wrote (or a mission file
`link_product.py` edited), fix it directly and re-run until clean, the same
escape hatch as `/add-mission`: never fabricate a value to make validation
pass — leave it `"unknown"`/`null` and, if it still can't pass, stop and
report the unresolved error to the user for this entry instead of marking
it validated, then move on to the next independent entry in the batch
rather than blocking the whole run on one bad entry.

## 4. Commit the entry

```bash
git add data/missions/<id>.yaml   # or data/products/<id>.yaml
git add data/missions/<source-mission-id>.yaml   # one per mission link_product.py touched, if a product
git commit -m "data: add <name> mission/product entry"
```

Commit **per entry**, on whatever branch is currently checked out (the
batch is expected to already be running on a dedicated branch, e.g.
`batch-1-initial-missions` — do not create a new branch per entry). This
is what makes a cutoff mid-batch non-destructive: every entry committed so
far survives even if the process dies before the next one finishes.

## 5. After the loop: open one PR for the whole batch

Once `python scripts/batch_state.py next` reports nothing left to do:

```bash
git push -u origin <current-branch>
gh pr create --title "Add batch: <batch file name>" --body "<summary>"
```

The PR body must:
- List every entry added (mission/product id, provider, one-line summary).
- Include a prominent **"Flagged for human review"** section, per entry,
  built from each entry's `flags.md` (or "No flags — all cited facts
  confirmed against their sources." for an entry with none) — the same
  running note you kept in step 2.
- Note that every entry is `review_status: agent-verified` because an
  independent `rs-verifier` subagent checked each one, and that flagged
  fields still need a human decision before or after merge.
- Mention if any entry was skipped (left at `verified` or earlier) because
  validation couldn't pass without fabricating data, so the reviewer knows
  it's still pending rather than assuming the batch is complete.

If the run is interrupted before reaching this step, do nothing further —
the next invocation of `/run-batch $ARGUMENTS` resumes from the ledger and
reaches this step once every entry is committed.
