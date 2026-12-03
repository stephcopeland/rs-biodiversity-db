---
description: List stale missions/products and refresh each one the user confirms
model: haiku
---

Find every mission or product entry that is stale, confirm with the user
which ones to refresh, then run the same refresh steps as `update-mission`
on each confirmed one.

You (this command) run on a cheap model. Finding stale entries is a
mechanical date comparison, so it runs as a free script rather than an
agent reading every file in `data/`.

## 1. Find stale entries

```bash
python scripts/find_stale.py
```

This reports every mission/product where either is true:

- Its `last_verified` date is more than 12 months before today.
- It is a mission with `status: planned` whose `start_date` has already
  passed (i.e. the launch/start date came and went without the entry being
  updated to reflect actual status).

(Pass `--format json` if you need to parse the output, or `--months N` to
use a different staleness threshold than 12.)

## 2. Report and confirm

Present the stale entries as a list (id, name, `last_verified`, and which
rule flagged it — stale `last_verified` or passed `start_date` on a
`planned` mission). Ask the user which of these to refresh now; do not
refresh anything without confirmation. The user may confirm all, a subset,
or none.

## 3. Refresh each confirmed entry

For each mission id the user confirms, run exactly the steps
`.claude/commands/update-mission.md` describes against that id, including
its checkpointing: write/extend `work/single-entry-batch.yaml` with one
entry per confirmed id, `init` it (idempotent, so a cutoff run resumes
instead of restarting), and advance each entry through the same stages,
dispatching the same subagents:

1. Re-gather by dispatching **`rs-gatherer`** (`agent/prompts/gather.md`),
   then `python scripts/batch_state.py mark "<id>" gathered`.
2. Re-draft the entry yourself (following `agent/prompts/extract.md`'s
   mapping rules) to update `status`/`products`/levels/`access`, and
   re-translate any changed free-text field per `agent/style-guide.md`
   where the refreshed facts confirm a change — exactly as
   `update-mission.md` step 3 describes. Then
   `python scripts/batch_state.py mark "<id>" translated`.
3. Only then re-verify — by dispatching **`rs-verifier`**
   (`agent/prompts/verify.md`), which always runs as a fresh instance with
   no access to this conversation. Give it only the re-drafted YAML's path
   and an output path for its flagged-fields list — not the re-gather
   notes, the old version of the entry, or your own reading of the sources.
   The verify subagent never edits field values; it only flags anything the
   sources no longer support. Keep its flagged-fields list verbatim for the
   PR, then `python scripts/batch_state.py mark "<id>" verified`. If you
   have no way to launch a separate agent, do not run `verify.md` yourself
   here; stop and tell the user.
4. Apply the review-status policy from `update-mission.md` step 5: once the
   verify subagent has returned, set `review_status: agent-verified` on the
   entry even if fields were flagged (flags never block the PR; they are
   listed prominently in it instead), and bump `last_verified` and
   `verified_by`. Then `python scripts/batch_state.py mark "<id>" written`.
5. Run `python scripts/validate.py` until it passes clean, stopping to
   report to the user instead of opening a PR if an error can't be resolved
   without fabricating data (leave the entry at `written` in that case).
   Once it passes: `python scripts/batch_state.py mark "<id>" validated`.

If a confirmed stale item is a product rather than a mission, refresh it the
same way but scoped to that product file and its parent mission's linked
product list — gather and verify only need to touch that product's fields,
not the whole mission record, unless the product's status change also
implies a mission-level change (e.g. the mission's `products` list should be
updated).

## 4. Open a PR

Open one PR per refreshed mission/product (or a combined PR covering all
items the user confirmed in this run, if the user prefers a single PR):

```bash
git checkout -b refresh-stale/<id-or-batch-name>
git add data/missions/<touched>.yaml data/products/<touched>.yaml
git commit -m "chore: refresh stale entries (<ids>)"
python scripts/batch_state.py mark "<id>" committed   # once per refreshed id
git push -u origin refresh-stale/<id-or-batch-name>
gh pr create --title "Refresh stale entries" --body "<diff summary>"
```

The PR body must start with a prominent **"Flagged for human review"**
section listing, per refreshed id, every field the verify subagent flagged
(field path, what was claimed, what verify found, why it was flagged) — or
"No flags — all cited facts confirmed against their sources." for an id with
none. It must then list, per refreshed id: what changed and why (citing the
source), the updated `last_verified` date, and the `review_status` change
if any.
