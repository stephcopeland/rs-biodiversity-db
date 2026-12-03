---
description: List stale missions/products and refresh each one the user confirms
---

Find every mission or product entry that is stale, confirm with the user
which ones to refresh, then run the same refresh steps as `update-mission`
on each confirmed one.

## 1. Find stale entries

Read every file in `data/missions/` and `data/products/`. An entry is stale
if either is true:

- Its `last_verified` date is more than 12 months before today.
- It is a mission with `status: planned` whose `start_date` has already
  passed (i.e. the launch/start date came and went without the entry being
  updated to reflect actual status).

## 2. Report and confirm

Present the stale entries as a list (id, name, `last_verified`, and which
rule flagged it — stale `last_verified` or passed `start_date` on a
`planned` mission). Ask the user which of these to refresh now; do not
refresh anything without confirmation. The user may confirm all, a subset,
or none.

## 3. Refresh each confirmed entry

For each mission id the user confirms, run exactly the steps
`.claude/commands/update-mission.md` describes against that id, in order:

1. Re-gather with `agent/prompts/gather.md`.
2. Re-draft the entry yourself (following `agent/prompts/extract.md`'s
   mapping rules) to update `status`/`products`/levels/`access`, and
   re-translate any changed free-text field per `agent/style-guide.md`
   where the refreshed facts confirm a change.
3. Only then re-verify — **in a fresh subagent, not in this conversation**.
   Use your subagent-dispatch tool to launch a new agent per re-drafted
   entry, giving it **only** that entry's re-drafted YAML (including its
   `sources` list) and an instruction to follow `agent/prompts/verify.md`,
   exactly as `update-mission.md` step 4 describes. Do not pass it the
   re-gather notes, the old version of the entry, or your own reading of
   the sources. The verify subagent never edits field values; it only flags
   anything the sources no longer support. Keep each subagent's
   flagged-fields list verbatim for the PR. If you have no way to launch a
   separate agent, do not run `verify.md` yourself here; stop and tell the
   user.
4. Apply the review-status policy from `update-mission.md` step 5: once the
   verify subagent has returned, set `review_status: agent-verified` on the
   entry even if fields were flagged (flags never block the PR; they are
   listed prominently in it instead), and bump `last_verified` and
   `verified_by`.
5. Run `python scripts/validate.py` until it passes clean, stopping to
   report to the user instead of opening a PR if an error can't be resolved
   without fabricating data.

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
