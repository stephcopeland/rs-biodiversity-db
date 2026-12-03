#!/usr/bin/env python3
"""Track per-entry progress through the gather -> extract -> translate ->
verify -> written -> validated -> committed pipeline, on disk, so a batch
run that gets cut off (e.g. by hitting a token allotment limit) can be
re-run and pick up where it stopped instead of repeating finished work.

This script does no LLM work itself — it only reads/writes plain YAML and
checks the filesystem/git, so running it costs no tokens.

Ledger file: work/batch-state.yaml (gitignored). Shape:

    batch: batch-1
    entries:
      - name: "Sentinel-2"      # the name/URL given in the batch file
        slug: sentinel-2        # kebab-case(name); work/<slug>/ holds artifacts
        kind: mission           # mission | product
        depends_on: []          # product entries list mission names/ids here
        stage: pending          # see STAGES below

Stages, in order: pending, gathered, extracted, translated, verified,
written, validated, committed.

A stage is only trusted if its on-disk artifact actually exists (or, for
"committed", if git actually has it committed) — `status`/`next` recompute
each entry's *effective* stage from the filesystem/git every time, falling
back to the lower stage silently if a later artifact is missing (e.g. a
crash mid-write left a stale "translated" entry in the ledger but no
translated.yaml file). This means a bad shutdown costs at most the one
in-flight step, never a silent skip-ahead.

Usage:
    python scripts/batch_state.py init <batch-file> [--work-dir DIR]
    python scripts/batch_state.py status [--work-dir DIR]
    python scripts/batch_state.py next [--work-dir DIR]
    python scripts/batch_state.py mark <name> <stage> [--work-dir DIR]

`init` is idempotent: re-running it against the same batch file does not
reset entries that already have progress.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

STAGES = [
    "pending",
    "gathered",
    "extracted",
    "translated",
    "verified",
    "written",
    "validated",
    "committed",
]


def slugify(name: str) -> str:
    """Kebab-case a mission/product name into the work/<slug>/ directory key.

    This is a best-effort slug for the *working directory*, independent of
    the schema `id` the extract step eventually assigns (which should
    normally match, but this script never assumes it must).
    """
    slug = name.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug or "entry"


def load_batch_file(path: Path) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or []
    if isinstance(data, dict):
        data = data.get("entries", [])
    return data


def load_ledger(ledger_path: Path) -> dict | None:
    if not ledger_path.exists():
        return None
    with open(ledger_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_ledger(ledger_path: Path, ledger: dict) -> None:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with open(ledger_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(ledger, f, sort_keys=False)


def init_batch(batch_file: Path, work_dir: Path, batch_name: str | None = None) -> dict:
    ledger_path = work_dir / "batch-state.yaml"
    existing = load_ledger(ledger_path)
    raw_entries = load_batch_file(batch_file)

    existing_by_key = {}
    if existing:
        for e in existing.get("entries", []):
            existing_by_key[(e["name"], e["kind"])] = e

    entries = []
    for raw in raw_entries:
        name = raw["name"]
        kind = raw["kind"]
        key = (name, kind)
        if key in existing_by_key:
            # Preserve progress for an entry already in the ledger.
            entries.append(existing_by_key[key])
            continue
        entries.append(
            {
                "name": name,
                "slug": slugify(name),
                "kind": kind,
                "depends_on": raw.get("depends_on", []),
                "stage": "pending",
            }
        )

    ledger = {
        "batch": batch_name or batch_file.stem,
        "entries": entries,
    }
    save_ledger(ledger_path, ledger)
    return ledger


def _data_dir_for_kind(kind: str) -> str:
    return "missions" if kind == "mission" else "products"


def _git_file_committed(path: Path, repo_root: Path) -> bool:
    """True if `path` is tracked by git, committed, and has no uncommitted
    changes (working tree clean for that path)."""
    if not path.exists():
        return False
    tracked = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "--error-unmatch", str(path)],
        capture_output=True,
    )
    if tracked.returncode != 0:
        return False
    diff = subprocess.run(
        ["git", "-C", str(repo_root), "diff", "--quiet", "HEAD", "--", str(path)],
        capture_output=True,
    )
    return diff.returncode == 0


def effective_stage(entry: dict, work_dir: Path, repo_root: Path = REPO_ROOT) -> str:
    """Recompute the stage actually supported by what's on disk/in git,
    never trusting the ledger's recorded stage past what still exists.

    `repo_root` is the repo whose data/ dir and git history to check
    against `written`/`committed` — it defaults to this real repo, but
    tests pass a sandboxed one so they never touch the real data/ tree."""
    slug = entry["slug"]
    entry_dir = work_dir / slug
    kind = entry["kind"]

    checks = [
        ("gathered", entry_dir / "facts.md", lambda p: p.exists()),
        ("extracted", entry_dir / "draft.yaml", lambda p: p.exists()),
        ("translated", entry_dir / "translated.yaml", lambda p: p.exists()),
        ("verified", entry_dir / "flags.md", lambda p: p.exists()),
    ]

    stage = "pending"
    for stage_name, path, check in checks:
        if check(path):
            stage = stage_name
        else:
            return stage

    # "written" needs to know the real schema id, which only exists once
    # extracted — read it from draft.yaml rather than assuming slug == id.
    entry_id = entry.get("id")
    if not entry_id:
        draft_path = entry_dir / "draft.yaml"
        if draft_path.exists():
            with open(draft_path, "r", encoding="utf-8") as f:
                draft = yaml.safe_load(f) or {}
            entry_id = draft.get("id")

    if not entry_id:
        return stage

    data_path = repo_root / "data" / _data_dir_for_kind(kind) / f"{entry_id}.yaml"
    if not data_path.exists():
        return stage
    stage = "written"

    # "validated" has no artifact of its own (validate.py is free to
    # re-run), so it stays recorded in the ledger once reached, as long as
    # "written" still holds.
    if entry.get("stage") in ("validated", "committed") and stage == "written":
        stage = "validated"
    else:
        return stage

    if entry.get("stage") == "committed" and _git_file_committed(data_path, repo_root):
        stage = "committed"

    return stage


def status(work_dir: Path, repo_root: Path = REPO_ROOT) -> list[dict]:
    ledger = load_ledger(work_dir / "batch-state.yaml")
    if not ledger:
        return []
    rows = []
    for entry in ledger["entries"]:
        rows.append(
            {
                "name": entry["name"],
                "kind": entry["kind"],
                "slug": entry["slug"],
                "stage": effective_stage(entry, work_dir, repo_root),
            }
        )
    return rows


def _dependencies_satisfied(entry: dict, rows_by_key: dict) -> bool:
    for dep in entry.get("depends_on", []):
        dep_row = rows_by_key.get(dep)
        if dep_row is None:
            # Not part of this batch — assume it's an already-committed
            # mission elsewhere in data/missions/; validate.py will catch
            # it if that assumption is wrong.
            continue
        if dep_row["stage"] != "committed":
            return False
    return True


def next_entry(work_dir: Path, repo_root: Path = REPO_ROOT) -> dict | None:
    ledger = load_ledger(work_dir / "batch-state.yaml")
    if not ledger:
        return None
    rows = status(work_dir, repo_root)
    rows_by_key = {r["name"]: r for r in rows}
    rows_by_key.update({r["slug"]: r for r in rows})

    for entry in ledger["entries"]:
        row = rows_by_key[entry["name"]]
        if row["stage"] == "committed":
            continue
        if not _dependencies_satisfied(entry, rows_by_key):
            continue
        return {**entry, "stage": row["stage"]}
    return None


def mark(name: str, new_stage: str, work_dir: Path, entry_id: str | None = None) -> dict:
    if new_stage not in STAGES:
        raise ValueError(f"unknown stage {new_stage!r}; must be one of {STAGES}")
    ledger_path = work_dir / "batch-state.yaml"
    ledger = load_ledger(ledger_path)
    if not ledger:
        raise FileNotFoundError(f"no ledger at {ledger_path}; run init first")

    for entry in ledger["entries"]:
        if entry["name"] == name or entry["slug"] == name:
            entry["stage"] = new_stage
            if entry_id:
                entry["id"] = entry_id
            save_ledger(ledger_path, ledger)
            return entry
    raise KeyError(f"no entry named or sluged {name!r} in ledger")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--work-dir", type=Path, default=REPO_ROOT / "work", help="ledger/artifact directory"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("batch_file", type=Path)
    p_init.add_argument("--batch-name")

    sub.add_parser("status")
    sub.add_parser("next")

    p_mark = sub.add_parser("mark")
    p_mark.add_argument("name")
    p_mark.add_argument("stage")
    p_mark.add_argument("--id", dest="entry_id")

    args = parser.parse_args()

    if args.command == "init":
        ledger = init_batch(args.batch_file, args.work_dir, args.batch_name)
        print(f"initialized {args.work_dir / 'batch-state.yaml'} with {len(ledger['entries'])} entries")
        return 0

    if args.command == "status":
        rows = status(args.work_dir)
        if not rows:
            print("no batch initialized (run `init` first)")
            return 0
        for row in rows:
            print(f"{row['stage']:>10}  {row['kind']:<8}  {row['name']}")
        return 0

    if args.command == "next":
        entry = next_entry(args.work_dir)
        if entry is None:
            print("nothing left to do (all entries committed, or blocked on missing dependencies)")
            return 0
        print(f"name: {entry['name']}")
        print(f"kind: {entry['kind']}")
        print(f"slug: {entry['slug']}")
        print(f"stage: {entry['stage']}")
        return 0

    if args.command == "mark":
        entry = mark(args.name, args.stage, args.work_dir, args.entry_id)
        print(f"marked {entry['name']!r} as {entry['stage']}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
