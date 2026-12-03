import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from lib.data_loader import load_vocab  # noqa: E402

VOCAB = REPO_ROOT / "schema" / "vocab.yaml"
AGENT_DIR = REPO_ROOT / "agent"
AGENT_PROMPTS = AGENT_DIR / "prompts"


@pytest.mark.parametrize("name", ["gather.md", "extract.md", "translate.md", "verify.md"])
def test_prompt_has_input_and_output_sections(name):
    text = (AGENT_PROMPTS / name).read_text()
    assert "## Input" in text and "## Output" in text


def test_style_guide_covers_every_wildlife_proxy():
    vocab = load_vocab(VOCAB)
    text = (AGENT_DIR / "style-guide.md").read_text()
    for proxy in vocab["wildlife_proxies"]:
        assert proxy["key"] in text
