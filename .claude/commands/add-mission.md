---
description: Research and add a new mission/product entry to the database
---

Research and add a new mission or product entry for **`$ARGUMENTS`** to the
remote-sensing-for-wildlife database, by running the full four-step pipeline
and then opening a PR.

If `$ARGUMENTS` is empty, ask the user which mission or product name (or
candidate URL) to research before doing anything else.

## 1. Run the pipeline

Follow these four prompt files in order, feeding each step's output to the
next exactly as each file's own "Input"/"Output" sections describe. Read each
file before executing its step — do not rely on a paraphrase of it.

1. `agent/prompts/gather.md` — research `$ARGUMENTS` and produce the raw,
   cited facts list.
2. `agent/prompts/extract.md` — map the raw facts onto
   `schema/mission.schema.json` (if `$ARGUMENTS` is a mission) or
   `schema/product.schema.json` (if it is a product), using
   `schema/vocab.yaml` for controlled-vocabulary fields.
3. `agent/prompts/translate.md` — rewrite the free-text fields into plain
   language per `agent/style-guide.md`.
4. `agent/prompts/verify.md` — re-open every cited source independently and
   produce the flagged-fields list. Do not let this step silently edit the
   draft; it only flags.

## 2. Write the file(s)

Write the resulting YAML to `data/missions/<id>.yaml` for a mission, and to
`data/products/<id>.yaml` for each product entry produced (a mission entry
may come with zero, one, or more new product entries if the source material
describes derived products). Use the `id` field (lowercase kebab-case slug)
as the filename stem.

## 3. Validate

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

## 4. Open a PR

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
- Any fields the `verify.md` step flagged for human attention — list each
  flagged field path, what was claimed, what verify found, and why it was
  flagged. If verify found no flags, say so explicitly in the PR body
  ("No flags — all cited facts confirmed against their sources.").
