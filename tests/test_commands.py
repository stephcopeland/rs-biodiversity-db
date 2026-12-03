from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
COMMANDS_DIR = REPO_ROOT / ".claude" / "commands"


@pytest.mark.parametrize(
    "name",
    [
        "add-mission.md",
        "add-product.md",
        "update-mission.md",
        "find-new-missions.md",
        "refresh-stale.md",
    ],
)
def test_command_has_description_frontmatter(name):
    text = (COMMANDS_DIR / name).read_text()
    assert text.startswith("---\n") and "description:" in text


@pytest.mark.parametrize(
    "name,must_reference",
    [
        (
            "add-mission.md",
            ["gather.md", "extract.md", "translate.md", "verify.md", "scripts/validate.py"],
        ),
        (
            "add-product.md",
            [
                "gather.md",
                "extract.md",
                "translate.md",
                "verify.md",
                "scripts/validate.py",
                "source_missions",
                "data/missions/",
            ],
        ),
        ("update-mission.md", ["gather.md", "verify.md", "scripts/validate.py"]),
        ("find-new-missions.md", ["gather.md"]),
        ("refresh-stale.md", ["update-mission", "last_verified"]),
    ],
)
def test_command_references_required_files(name, must_reference):
    text = (COMMANDS_DIR / name).read_text()
    for ref in must_reference:
        assert ref in text


def test_add_product_step_headings_are_present_and_in_order():
    """Deleting the source-mission-existence check or the linking step would
    silently drop one of the two behaviors unique to this command; pin both
    headings and their order so removing either fails this test."""
    text = (COMMANDS_DIR / "add-product.md").read_text()
    headings = [
        "## 1. Run gather, extract, and translate",
        "## 2. Confirm every source mission already exists",
        "## 3. Verify with a fresh, independent subagent",
        "## 4. Set `review_status` and write the product file",
        "## 5. Link the new product into its source mission(s)",
        "## 6. Validate",
        "## 7. Open a PR",
    ]
    positions = [text.index(h) for h in headings]  # raises if any heading is missing
    assert positions == sorted(positions)


def test_add_product_requires_source_missions_to_exist_first():
    text = (COMMANDS_DIR / "add-product.md").read_text()
    assert "Do not invent a mission entry" in text
    assert "drop the missing id" in text
    assert "/add-mission <name>" in text


def test_add_product_links_into_source_missions():
    text = (COMMANDS_DIR / "add-product.md").read_text()
    assert "Append the id rather than" in text
    assert "`products` array" in text
    assert "git add data/missions/" in text


def test_add_product_never_writes_a_new_mission_entry():
    text = (COMMANDS_DIR / "add-product.md").read_text()
    # add-product.md reads/checks and edits existing mission files, but must never
    # instruct writing a brand-new mission file the way add-mission.md does.
    assert "Write the resulting YAML to `data/missions/" not in text
    assert "schema/mission.schema.json" not in text
