---
description: Research and add a new mission/product entry to the database
---

Research and add a new mission or product entry for **`$ARGUMENTS`** to the
remote-sensing-for-wildlife database, by running the full four-step pipeline
(gather → extract → translate in this conversation, then verify in a
separate, fresh subagent) and then opening a PR.

If `$ARGUMENTS` is empty, ask the user which mission or product name (or
candidate URL) to research before doing anything else.

## 1. Run gather, extract, and translate

Follow these three prompt files in order, feeding each step's output to the
next exactly as each file's own "Input"/"Output" sections describe. Read each
file before executing its step — do not rely on a paraphrase of it.

1. `agent/prompts/gather.md` — research `$ARGUMENTS` and produce the raw,
   cited facts list.
2. `agent/prompts/extract.md` — map the raw facts onto
   `schema/mission.schema.json` (if `$ARGUMENTS` is a mission) or
   `schema/product.schema.json` (if it is a product), using
   `schema/vocab.yaml` for controlled-vocabulary fields. As `extract.md`
   says, leave `review_status` unset at this stage — it is set in step 3
   below, only after independent verification.
3. `agent/prompts/translate.md` — rewrite the free-text fields into plain
   language per `agent/style-guide.md`.

The result is one translated draft YAML per entry (the mission, plus each
product entry if the source material describes derived products).

## 2. Verify with a fresh, independent subagent

The verify step must **not** run in this same conversation. You have just
researched and written the draft, so you are anchored on your own reading of
the sources; the point of verification is a separate pass with fresh eyes.

For each translated draft entry (mission and each product), use your
subagent-dispatch tool to launch a **new** agent with no access to this
conversation. Give it **only**:

- the translated draft YAML for that one entry (which includes its
  `sources` list of `{id, url, title, accessed}` entries), and
- an instruction to read and follow `agent/prompts/verify.md` (and the
  `agent/style-guide.md` evidence rules that `verify.md` references) and
  return the unmodified draft plus its flagged-fields list.

Do **not** pass it the gather notes, the raw-facts list, the extract or
translate reasoning, or your own summary of what the sources say — it must
re-open every cited source and judge it independently. A suitable prompt is:

> Read `agent/prompts/verify.md` and follow it exactly. Here is the draft
> YAML entry to verify (its `sources` list is included). Re-open every
> source URL yourself. Do not edit any field value. Return the flagged-fields
> list in the format `verify.md` specifies, or say explicitly "No flags —
> all cited facts confirmed against their sources."
>
> ```yaml
> <the translated draft YAML for this one entry>
> ```

Independent entries may be verified by parallel subagents. Wait for every
verify subagent to return, and keep each one's flagged-fields list verbatim
for the PR in step 5. If a verify subagent edited field values anyway,
discard its edits and use your translated draft unchanged.

If you have no way to launch a separate agent, do **not** fall back to
running `verify.md` yourself in this conversation and do not mark the entry
`agent-verified`; stop and tell the user that independent verification
could not be run.

## 3. Set `review_status` and write the file(s)

**Review-status policy:** once the fresh verify subagent has returned for an
entry, set that entry's `review_status: agent-verified` — this value means
"the independent verifier subagent has checked it", and is never set before
that. Flags do **not** block the entry or the PR: an entry with flagged
fields still gets `agent-verified`, but every flagged field must be listed
prominently in the PR description (step 5) so the human reviewer resolves
it. This matches `verify.md`'s "flag, don't fix" rule — neither the verifier
nor this command silently changes flagged values.

Write the resulting YAML to `data/missions/<id>.yaml` for a mission, and to
`data/products/<id>.yaml` for each product entry produced (a mission entry
may come with zero, one, or more new product entries if the source material
describes derived products). Use the `id` field (lowercase kebab-case slug)
as the filename stem.

## 4. Validate

Run:

```bash
python scripts/validate.py
```

If it reports any errors against the new file(s), fix them directly (schema
violations, vocabulary key typos, missing required fields, etc.) and re-run
`python scripts/validate.py` until it passes clean. Do not silently invent
data to satisfy validation — if a required field is only satisfiable by a
guess, leave it `"unknown"`/`null` as extract.md specifies and let validation
guide you to a genuinely missing structural issue instead. If an error
can't be resolved without fabricating data, stop here and report the
unresolved validation error to the user instead of opening a PR.

## 5. Open a PR

Once validation passes:

```bash
git checkout -b add-mission/<id>
git add data/missions/<id>.yaml
git add data/products/<product-id-1>.yaml   # one `git add` per product file produced
git commit -m "feat: add <name> mission/product entry"
git push -u origin add-mission/<id>
gh pr create --title "Add <name>" --body "<summary>"
```

The PR body must summarize:
- What was added (mission and/or product id(s), provider, one-line summary).
- A prominent **"Flagged for human review"** section near the top, listing
  every field the step-2 verify subagent(s) flagged, per entry — each
  flagged field path, what was claimed, what verify found, and why it was
  flagged. If an entry had no flags, say so explicitly for that entry
  ("No flags — all cited facts confirmed against their sources.").
- A note that each entry is `review_status: agent-verified` because an
  independent verifier subagent checked it, and that flagged fields still
  need a human decision before or after merge.
