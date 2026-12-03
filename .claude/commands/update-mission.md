---
description: Refresh an existing mission/product entry against current sources
---

Refresh the existing entry for mission id **`$ARGUMENTS`** by re-running
research against its current sources and any new ones, then opening a PR with
a diff summary.

If `$ARGUMENTS` is empty, ask the user for the mission id (the filename stem
in `data/missions/`) before doing anything else.

## 1. Load the current entry

Read `data/missions/$ARGUMENTS.yaml`. Also read every product file listed in
its `products` field (each `data/products/<product-id>.yaml`) — those get
refreshed together with the mission, since their status/levels/access can
change independently of the mission record itself.

## 2. Re-gather

Follow `agent/prompts/gather.md` against the mission (and each linked
product), using the entry's existing `sources` URLs as a starting point but
also searching for anything new (status changes, new products, decommission
announcements, updated access methods) per the source hierarchy in
`gather.md`. Do not assume the existing draft is correct — gather fresh,
cited facts as if starting from scratch, so stale claims get genuinely
replaced rather than just re-confirmed by habit.

## 3. Re-verify

Follow `agent/prompts/verify.md` against the refreshed draft: re-open every
source (old and newly gathered) and check that the entry's fields —
`status`, `products`, `normalized_level`/`provider_level_label`, `access`,
`cost_tier`, and every other field — still match what the sources say.
Update `status`, `products`, processing levels, and `access` directly where
the re-gathered facts confirm a change; flag (don't silently resolve) any
claim the sources no longer clearly support, exactly as `verify.md`
specifies.

Apply `agent/prompts/translate.md`/`agent/style-guide.md` to any rewritten
free-text field (`summary`, `example_uses[].description`,
`resolution.plain_text`, `revisit.plain_text`) if its underlying facts
changed.

## 4. Bump `last_verified`

Set `last_verified` to today's date on the mission file and on every product
file touched in this refresh, and update `verified_by` to the current
agent/runner identity.

## 5. Validate

Run:

```bash
python scripts/validate.py
```

Fix any reported errors and re-run until it passes clean.

## 6. Open a PR

```bash
git checkout -b update-mission/$ARGUMENTS
git add data/missions/$ARGUMENTS.yaml data/products/<touched-product-ids>.yaml
git commit -m "chore: refresh $ARGUMENTS mission/product entry"
git push -u origin update-mission/$ARGUMENTS
gh pr create --title "Refresh $ARGUMENTS" --body "<diff summary>"
```

The PR body must include a diff summary: which fields changed and why (cite
the source that drove each change), plus any fields the re-verify step
flagged for human attention. If nothing changed besides `last_verified`, say
so explicitly.
