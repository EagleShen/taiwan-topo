"""docs/taginfo.json is what tools/generate_taginfo.py makes from the tag
mapping (make taginfo). Taginfo reads it from GitHub, so a mapping change
committed without it leaves the published list behind."""
from __future__ import annotations

import json
import subprocess
import sys


def test_taginfo_json_is_up_to_date(root, tmp_path):
    out = tmp_path / "taginfo.json"
    subprocess.run([sys.executable, str(root / "tools" / "generate_taginfo.py"), "-o", str(out)],
                   check=True, stdout=subprocess.DEVNULL)
    committed = json.loads((root / "docs" / "taginfo.json").read_text(encoding="utf-8"))
    fresh = json.loads(out.read_text(encoding="utf-8"))
    assert fresh == committed, "docs/taginfo.json is stale: run make taginfo and commit it"
