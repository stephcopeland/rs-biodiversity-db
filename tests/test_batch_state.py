import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import batch_state as bs  # noqa: E402


@pytest.fixture
def work_dir(tmp_path):
    return tmp_path / "work"


@pytest.fixture
def batch_file(tmp_path):
    path = tmp_path / "batch.yaml"
    path.write_text(
        yaml.safe_dump(
            [
                {"name": "Test Sat", "kind": "mission"},
                {
                    "name": "Test Sat Product",
                    "kind": "product",
                    "depends_on": ["Test Sat"],
                },
            ]
        )
    )
    return path


def test_slugify():
    assert bs.slugify("GEDI (Global Ecosystem Dynamics Investigation)") == "gedi-global-ecosystem-dynamics-investigation"
    assert bs.slugify("Sentinel-2") == "sentinel-2"
    assert bs.slugify("  Multi   Space  ") == "multi-space"


def test_init_creates_ledger_with_pending_entries(batch_file, work_dir):
    ledger = bs.init_batch(batch_file, work_dir)
    assert ledger["batch"] == "batch"
    assert len(ledger["entries"]) == 2
    assert all(e["stage"] == "pending" for e in ledger["entries"])
    assert (work_dir / "batch-state.yaml").exists()


def test_init_is_idempotent_and_preserves_progress(batch_file, work_dir):
    bs.init_batch(batch_file, work_dir)
    bs.mark("Test Sat", "gathered", work_dir)

    # Re-running init against the same batch file must not reset progress.
    ledger = bs.init_batch(batch_file, work_dir)
    entry = next(e for e in ledger["entries"] if e["name"] == "Test Sat")
    assert entry["stage"] == "gathered"


def test_mark_updates_stage_and_id(batch_file, work_dir):
    bs.init_batch(batch_file, work_dir)
    entry = bs.mark("Test Sat", "extracted", work_dir, entry_id="test-sat")
    assert entry["stage"] == "extracted"
    assert entry["id"] == "test-sat"


def test_mark_unknown_entry_raises(batch_file, work_dir):
    bs.init_batch(batch_file, work_dir)
    with pytest.raises(KeyError):
        bs.mark("Nonexistent", "gathered", work_dir)


def test_mark_unknown_stage_raises(batch_file, work_dir):
    bs.init_batch(batch_file, work_dir)
    with pytest.raises(ValueError):
        bs.mark("Test Sat", "not-a-real-stage", work_dir)


def test_effective_stage_falls_back_when_artifact_missing(batch_file, work_dir):
    """A crash mid-write can leave the ledger claiming a later stage than
    what's actually on disk (e.g. the process died after `mark translated`
    but before translated.yaml was flushed in a prior step, or an artifact
    was manually deleted). effective_stage must recompute from disk, not
    trust the recorded stage, so a resumed run re-does the real gap rather
    than skipping it."""
    bs.init_batch(batch_file, work_dir)
    bs.mark("Test Sat", "translated", work_dir)  # ledger says translated...
    # ...but no artifacts were ever written.
    rows = bs.status(work_dir)
    row = next(r for r in rows if r["name"] == "Test Sat")
    assert row["stage"] == "pending"


def test_effective_stage_matches_real_artifacts(batch_file, work_dir):
    bs.init_batch(batch_file, work_dir)
    bs.mark("Test Sat", "translated", work_dir)
    entry_dir = work_dir / "test-sat"
    entry_dir.mkdir(parents=True)
    (entry_dir / "facts.md").write_text("facts")
    (entry_dir / "draft.yaml").write_text("id: test-sat\n")

    rows = bs.status(work_dir)
    row = next(r for r in rows if r["name"] == "Test Sat")
    assert row["stage"] == "extracted"  # translated.yaml is missing


def test_next_entry_skips_committed_and_blocked_dependents(batch_file, work_dir):
    bs.init_batch(batch_file, work_dir)

    entry = bs.next_entry(work_dir)
    assert entry["name"] == "Test Sat"  # the product depends on it

    # Mark the mission done enough that its dependent should now be next,
    # by directly asserting dependency gating rather than needing a full
    # committed mission on disk for this unit test.
    rows_by_key = {"Test Sat": {"stage": "committed"}, "Test Sat Product": {"stage": "pending"}}
    assert bs._dependencies_satisfied(
        {"depends_on": ["Test Sat"]}, rows_by_key
    )
    assert not bs._dependencies_satisfied(
        {"depends_on": ["Test Sat"]}, {"Test Sat": {"stage": "gathered"}}
    )


def _make_sandboxed_repo(tmp_path):
    """A throwaway git repo with data/missions and data/products, so
    'written'/'committed' checks never touch the real repository."""
    import subprocess

    repo_root = tmp_path / "repo"
    (repo_root / "data" / "missions").mkdir(parents=True)
    (repo_root / "data" / "products").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=repo_root, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_root, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo_root, check=True)
    return repo_root


def _commit_entry(repo_root, work_dir, slug, kind, entry_id):
    """Create the full chain of per-stage artifacts plus a committed data
    file, so effective_stage can genuinely reach 'committed' for this
    entry rather than relying on the ledger's recorded stage."""
    import subprocess

    entry_dir = work_dir / slug
    entry_dir.mkdir(parents=True)
    (entry_dir / "facts.md").write_text("facts")
    (entry_dir / "draft.yaml").write_text(f"id: {entry_id}\n")
    (entry_dir / "translated.yaml").write_text(f"id: {entry_id}\n")
    (entry_dir / "flags.md").write_text("No flags.")

    data_subdir = "missions" if kind == "mission" else "products"
    data_path = repo_root / "data" / data_subdir / f"{entry_id}.yaml"
    data_path.write_text(f"id: {entry_id}\n")
    subprocess.run(["git", "add", str(data_path)], cwd=repo_root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", f"add {entry_id}"], cwd=repo_root, check=True)


def test_next_entry_returns_none_when_all_committed(batch_file, work_dir, tmp_path):
    repo_root = _make_sandboxed_repo(tmp_path)
    bs.init_batch(batch_file, work_dir)

    _commit_entry(repo_root, work_dir, "test-sat", "mission", "test-sat")
    bs.mark("Test Sat", "committed", work_dir, entry_id="test-sat")

    _commit_entry(repo_root, work_dir, "test-sat-product", "product", "test-sat-product")
    bs.mark("Test Sat Product", "committed", work_dir, entry_id="test-sat-product")

    assert bs.status(work_dir, repo_root) == [
        {"name": "Test Sat", "kind": "mission", "slug": "test-sat", "stage": "committed"},
        {
            "name": "Test Sat Product",
            "kind": "product",
            "slug": "test-sat-product",
            "stage": "committed",
        },
    ]
    assert bs.next_entry(work_dir, repo_root) is None


def test_dependency_not_in_batch_is_assumed_satisfied():
    """A product depending on a mission that isn't part of this batch (it's
    already committed in an earlier batch) shouldn't block forever just
    because it has no ledger row."""
    assert bs._dependencies_satisfied({"depends_on": ["Some Older Mission"]}, {})
