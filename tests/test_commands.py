from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
COMMANDS_DIR = REPO_ROOT / ".claude" / "commands"


@pytest.mark.parametrize(
    "name",
    ["add-mission.md", "update-mission.md", "find-new-missions.md", "refresh-stale.md"],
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
        ("update-mission.md", ["gather.md", "verify.md", "scripts/validate.py"]),
        ("find-new-missions.md", ["gather.md"]),
        ("refresh-stale.md", ["update-mission", "last_verified"]),
    ],
)
def test_command_references_required_files(name, must_reference):
    text = (COMMANDS_DIR / name).read_text()
    for ref in must_reference:
        assert ref in text
