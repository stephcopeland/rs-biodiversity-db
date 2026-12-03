from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
COMMANDS_DIR = REPO_ROOT / ".claude" / "commands"


def _text():
    return (COMMANDS_DIR / "run-batch.md").read_text()


def test_resumable_via_idempotent_init():
    text = _text()
    assert "idempotent" in text.lower()


def test_dispatches_one_entry_one_stage_at_a_time():
    text = _text()
    assert "one stage at a time" in text


def test_commits_per_entry_not_once_at_the_end():
    """The whole point of per-entry commits is that a cutoff mid-batch
    doesn't lose already-finished entries; pin the instruction that commits
    happen inside the loop, not only after every entry is done."""
    text = _text()
    assert "Commit **per entry**" in text or "Commit per entry" in text


def test_opens_exactly_one_pr_for_the_whole_batch():
    text = _text()
    assert "## 5. After the loop: open one PR for the whole batch" in text


def test_never_blocks_whole_batch_on_one_bad_entry():
    text = _text()
    assert "move on to the next independent entry" in text


def test_stage_table_lists_all_four_pipeline_stages_in_order():
    text = _text()
    table_start = text.index("| `pending` |")
    table = text[table_start:]
    positions = [table.index(s) for s in ["`pending`", "`gathered`", "`extracted`", "`translated`"]]
    assert positions == sorted(positions)
