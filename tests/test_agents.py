from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = REPO_ROOT / ".claude" / "agents"

AGENT_SPECS = {
    "rs-gatherer.md": {"model": "sonnet", "prompt": "gather.md"},
    "rs-extractor.md": {"model": "haiku", "prompt": "extract.md"},
    "rs-translator.md": {"model": "sonnet", "prompt": "translate.md"},
    "rs-verifier.md": {"model": "sonnet", "prompt": "verify.md"},
}


@pytest.mark.parametrize("name", AGENT_SPECS)
def test_agent_has_name_description_tools_model_frontmatter(name):
    text = (AGENTS_DIR / name).read_text()
    assert text.startswith("---\n")
    for field in ("name:", "description:", "tools:", "model:"):
        assert field in text


@pytest.mark.parametrize("name,spec", AGENT_SPECS.items())
def test_agent_uses_its_assigned_model(name, spec):
    text = (AGENTS_DIR / name).read_text()
    assert f"model: {spec['model']}" in text


@pytest.mark.parametrize("name,spec", AGENT_SPECS.items())
def test_agent_references_its_prompt_file(name, spec):
    text = (AGENTS_DIR / name).read_text()
    assert spec["prompt"] in text


@pytest.mark.parametrize("name", AGENT_SPECS)
def test_agent_reply_is_a_single_status_line_not_file_contents(name):
    """Each pipeline subagent must report back with one short status line
    rather than the file contents it produced — this is what keeps the
    orchestrator's context (and therefore cost) small across a batch of
    many entries, so pin the instruction rather than let it drift."""
    text = (AGENTS_DIR / name).read_text()
    assert "one line only" in text.lower() or "one-line" in text.lower()


def test_verifier_is_instructed_not_to_read_earlier_pipeline_artifacts():
    text = (AGENTS_DIR / "rs-verifier.md").read_text()
    assert "facts.md" in text
    assert "draft.yaml" in text
    assert "Do not read" in text


def test_verifier_tools_do_not_include_the_extractor_or_translator_scripts():
    """Sanity check that rs-verifier's tool list is read/fetch/write only
    (no Bash), so it can't be given a shortcut around re-opening sources
    itself."""
    text = (AGENTS_DIR / "rs-verifier.md").read_text()
    tools_line = next(line for line in text.splitlines() if line.startswith("tools:"))
    assert "Bash" not in tools_line
