---
description: Research and add a new mission/product entry to the database
model: haiku
---

Research and add a new mission or product entry for **`$ARGUMENTS`** to the
remote-sensing-for-wildlife database, by running the full four-step pipeline
(gather → extract → translate → verify, each dispatched to its own
model-tiered subagent — see below) and then opening a PR.

If `$ARGUMENTS` is empty, ask the user which mission or product name (or
candidate URL) to research before doing anything else.

You (this command) run on a cheap model and do no research yourself. Each
pipeline step is a dedicated subagent defined in `.claude/agents/` that
reads its own prompt file (`rs-gatherer` → `agent/prompts/gather.md`,
`rs-extractor` → `extract.md`, `rs-translator` → `translate.md`,
`rs-verifier` → `verify.md`) and writes its output to disk — you dispatch
it, then check its output file exists rather than reading the file's
content into your own context. This also gives you a free checkpoint per
step: if the run is cut off partway (e.g. a token-allotment limit),
re-running `/add-mission $ARGUMENTS` resumes from the last completed step
instead of repeating finished work.

## 0. Checkpoint the entry

Write a one-entry batch file to `work/single-entry-batch.yaml`:

```yaml
- name: "$ARGUMENTS"
  kind: mission
```

(Default `kind` to `mission` here — you don't know yet whether the target
turns out to be a product until gather/extract run; `/add-product` is the
command to use when you already know it's a product for an existing
mission.) Then:

```bash
python scripts/batch_state.py init work/single-entry-batch.yaml
python scripts/batch_state.py next
```

`init` is idempotent, so re-running `/add-mission $ARGUMENTS` after a
cutoff preserves whatever stage the entry already reached instead of
resetting it to `pending`.

## 1. Advance through gather → extract → translate

Using `python scripts/batch_state.py next`'s reported stage for this entry,
advance it **one stage at a time**, marking progress after each:

| Stage | Dispatch | Then mark |
|---|---|---|
| `pending` | **`rs-gatherer`** with `$ARGUMENTS` and output path `work/<slug>/facts.md` | `python scripts/batch_state.py mark "$ARGUMENTS" gathered` |
| `gathered` | **`rs-extractor`** with input `work/<slug>/facts.md`, whether it's a mission or product (now determinable from the facts), and output path `work/<slug>/draft.yaml` | Read just the `id:` line of `draft.yaml`, then `python scripts/batch_state.py mark "$ARGUMENTS" extracted --id <id>` |
| `extracted` | **`rs-translator`** with input `work/<slug>/draft.yaml` and output path `work/<slug>/translated.yaml` | `python scripts/batch_state.py mark "$ARGUMENTS" translated` |

Do not read `facts.md`, `draft.yaml`, or `translated.yaml` yourself at this
point — the subagents read and write them directly; you only pass paths.

The result is one translated draft YAML per entry (the mission, plus each
product entry if the source material describes derived products — run
steps 0–1 for each product as its own tracked entry, named e.g.
"`$ARGUMENTS` — <product name>").

## 2. Verify with the fresh, independent `rs-verifier` subagent

Dispatch **`rs-verifier`** with input `work/<slug>/translated.yaml` and
output path `work/<slug>/flags.md`. This agent is already isolated from
this conversation — invoking any agent type (other than a same-conversation
fork) always starts it with no access to your context, which is exactly
the independence `agent/prompts/verify.md` requires. Give it nothing beyond
the two file paths; do not summarize the sources or your reasoning to it.

Independent entries (a mission and its separate products) may be verified
by parallel subagent dispatches. Once it returns, run:

```bash
python scripts/batch_state.py mark "$ARGUMENTS" verified
```

and read `work/<slug>/flags.md` for the PR body in step 5 — this is the
only research artifact you read directly in this command, since writing
the real data file in step 3 requires it.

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
as the filename stem. Then:

```bash
python scripts/batch_state.py mark "$ARGUMENTS" written
```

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
unresolved validation error to the user instead of opening a PR (leave the
entry at `written` in the ledger rather than marking it `validated`).

Once it passes:

```bash
python scripts/batch_state.py mark "$ARGUMENTS" validated
```

## 5. Open a PR

```bash
git checkout -b add-mission/<id>
git add data/missions/<id>.yaml
git add data/products/<product-id-1>.yaml   # one `git add` per product file produced
git commit -m "feat: add <name> mission/product entry"
python scripts/batch_state.py mark "$ARGUMENTS" committed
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
