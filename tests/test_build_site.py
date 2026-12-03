import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_site import build_site  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures"
VOCAB = REPO_ROOT / "schema" / "vocab.yaml"
SITE_SRC = REPO_ROOT / "site" / "src"


def test_build_site_writes_data_json_and_copies_assets(tmp_path):
    build_site(FIXTURES / "valid" / "missions", FIXTURES / "valid" / "products", VOCAB, SITE_SRC, tmp_path)
    data = json.loads((tmp_path / "data.json").read_text())
    assert {m["id"] for m in data["missions"]} == {"test-sat", "test-decom"}
    assert (tmp_path / "index.html").exists()
    assert (tmp_path / "app.js").exists()
    assert (tmp_path / "style.css").exists()
