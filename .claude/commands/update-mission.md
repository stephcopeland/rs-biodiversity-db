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

## 3. Re-draft

Before running the verify step (step 4), incorporate the re-gathered facts
into the existing draft yourself, following `agent/prompts/extract.md`'s mapping
rules: update `status`, `products`, `normalized_level`/
`provider_level_label`, `access`, `cost_tier`, and any other field directly
where the re-gathered facts confirm a change, the same way `extract.md`
would map facts onto fields for a brand-new entry. This is a plain field
edit, not `verify.md`'s job — `verify.md` itself never writes to field
values.

Apply `agent/prompts/translate.md`/`agent/style-guide.md` to any rewritten
free-text field (`summary`, `example_uses[].description`,
`resolution.plain_text`, `revisit.plain_text`) if its underlying facts
changed.

## 4. Re-verify with a fresh, independent subagent

Only once the re-draft above is done, run `agent/prompts/verify.md` — but
**not** in this same conversation. You have just re-gathered and re-drafted
the entry, so you are anchored on your own reading of the sources; the
point of verification is a separate pass with fresh eyes.

For the re-drafted mission and for each re-drafted product file, use your
subagent-dispatch tool to launch a **new** agent with no access to this
conversation. Give it **only**:

- the re-drafted YAML for that one entry (which includes its full `sources`
  list — old and newly gathered `{id, url, title, accessed}` entries), and
- an instruction to read and follow `agent/prompts/verify.md` (and the
  `agent/style-guide.md` evidence rules it references) and return the
  unmodified draft plus its flagged-fields list.

Do **not** pass it the re-gather notes, the old version of the entry, a
summary of what changed, or your own reading of the sources. A suitable
prompt is:

> Read `agent/prompts/verify.md` and follow it exactly. Here is the draft
> YAML entry to verify (its `sources` list is included). Re-open every
> source URL yourself and check every field — including `status`,
> `products`, `normalized_level`/`provider_level_label`, `access`, and
> `cost_tier`. Do not edit any field value. Return the flagged-fields list
> in the format `verify.md` specifies, or say explicitly "No flags — all
> cited facts confirmed against their sources."
>
> ```yaml
> <the re-drafted YAML for this one entry>
> ```

As `verify.md` specifies, the verify subagent **never edits field values**;
it only flags, for human attention, any claim the sources no longer clearly
support (dead link, changed page, status that's moved on again since your
re-draft, etc.) or any `wildlife_proxies`/`measurement_categories`/
`sensor_types` tag the sources don't actually support. If a verify subagent
edited values anyway, discard its edits and keep your re-draft. Keep each
subagent's flagged-fields list verbatim for the PR in step 7.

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
agent/runner identity.

## 6. Validate

Run:

```bash
python scripts/validate.py
```

Fix any reported errors and re-run until it passes clean. If an error can't
be resolved without fabricating data (e.g. a required field has no
sourced value), stop here: leave the field `"unknown"`/`null` as
`extract.md` specifies, report the unresolved validation error to the user,
and do not proceed to opening a PR until it's addressed.

## 7. Open a PR

```bash
git checkout -b update-mission/$ARGUMENTS
git add data/missions/$ARGUMENTS.yaml
git add data/products/<product-id-1>.yaml   # one per touched product file
git commit -m "chore: refresh $ARGUMENTS mission/product entry"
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
