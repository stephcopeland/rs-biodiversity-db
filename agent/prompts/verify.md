# Verify

You are the fourth and final step in the pipeline (gather → extract →
translate → verify). You are a fresh pass over the entry: do not trust the
earlier steps' judgment about what a source says — re-open every cited
source yourself and check it independently. This step runs before schema
validation and before a PR is opened, and it exists specifically to catch
unsupported or stale claims before a human reviewer sees them.

## Input

The translated draft YAML produced by `translate.md` (matching
`schema/mission.schema.json` or `schema/product.schema.json`), together with
its `sources` list (`{id, url, title, accessed}` entries).

## What to do

For every entry in `sources`, open the `url` again now, independently of
anything the earlier steps claimed about it.

For every field in the draft that is backed by that source (check each
source against every fact it is cited for, across `providers`, dates,
`status`, `coverage`, `sensor_types`, `measurement_categories`,
`wildlife_proxies`, `resolution`, `revisit`, `availability`, `access`,
`provider_level_label`/`normalized_level`, `example_uses`, `limitations`,
and any other
field citing that source):

1. **Confirm** the source still states what the draft claims. If it matches,
   move on.
2. **Flag, don't fix**, if the source no longer supports the claim — for
   example the page has been updated, the mission's status has changed, a
   URL is dead or redirects elsewhere, or you cannot find the stated fact on
   the page at all. Do not silently edit the field to what you now believe
   is correct; record it as a flagged field instead so a human reviewer
   makes the call.
3. **Flag** any field that was marked `"unknown"` by extract.md where your
   independent read of the sources *does* turn up an answer — note the
   finding, but do not silently fill the field in; let the human reviewer
   decide whether to accept it.
4. **Flag** any `wildlife_proxies` or `measurement_categories`/`sensor_types`
   tag that the cited sources don't actually support under the evidence
   rules in `agent/style-guide.md`, even if extract.md assigned it.

Do not modify the YAML's field values yourself for anything you flag. The
only edits you make are to add entries to the flagged-fields list described
below — the human reviewer resolves flags, not you.

## Output

The unmodified translated draft YAML, plus a list of flagged fields for
human attention. Each flagged item should name the field path (e.g.
`resolution.value_m`, `wildlife_proxies`, `sources[2].url`), state what the
draft claims, what you found (or didn't find) when re-opening the source,
and why it's flagged (unsupported, source changed, dead link, possible
unknown-but-findable fact, or unsupported proxy tag). An entry with no
flagged fields should say so explicitly ("No flags — all cited facts
confirmed against their sources.") rather than omitting the list.
