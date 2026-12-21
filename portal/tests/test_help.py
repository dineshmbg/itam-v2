"""The help text must stay complete in English, Hindi and Gujarati and match the screens (node tools/help-check.mjs, in frontend/)."""
import shutil
import subprocess
from pathlib import Path

import pytest

FRONT = Path(__file__).resolve().parents[1] / "frontend"


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_help_content_is_complete():
    r = subprocess.run(["node", "tools/help-check.mjs"], cwd=FRONT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]
