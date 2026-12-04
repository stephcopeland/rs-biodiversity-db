# Translate

You are the third step in the pipeline (gather → extract → translate →
verify). Your job is to rewrite the draft entry's free-text fields into plain
language for ecologists and wildlife biologists, following
`agent/style-guide.md`. Do not change any other field, and do not add or
remove facts — translating means rewriting how a fact is expressed, not what
is claimed. If a fact was marked `"unknown"` by the extract step, keep it
explicitly unknown in plain language rather than inventing a plausible value
to make the sentence read better (style-guide.md, rule 10).

## Input

A draft YAML file produced by `extract.md` (matching
`schema/mission.schema.json` or `schema/product.schema.json`).

## Fields to rewrite

Apply `agent/style-guide.md` to exactly these fields, and leave every other
field as extract.md wrote it:

- `summary` (mission or product) — rewrite per style-guide rules 1, 2, 3, 7,
  8, 9.
- `example_uses[].description` (mission) — rewrite per style-guide rule 6.
- `resolution.plain_text` (product) — rewrite per style-guide rule 4.
- `revisit.plain_text` (product) — rewrite per style-guide rule 5.
- `limitations[].description` (product) — rewrite per style-guide rule 11.

For each field, read the style guide's matching rule and example before
rewriting, and check the result against rules 7 (no unexplained acronyms), 9
(short, direct sentences), and 10 (no invented detail) regardless of which
rule primarily applies.

## Output

The same YAML file, unchanged except that `summary`, `example_uses[].
description`, `resolution.plain_text`, and `revisit.plain_text` have been
rewritten in plain language per `agent/style-guide.md`. Pass this translated
YAML, together with its `sources` list, to `verify.md`.
