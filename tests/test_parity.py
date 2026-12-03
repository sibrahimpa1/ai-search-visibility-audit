import json
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from sightline import audit, checks

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js not installed")
def test_health_score_same_in_browser_and_python():
    base = audit.run()["findings"]
    rnd = random.Random(7)
    cases = [base, [], base[:3]] + [rnd.sample(base, rnd.randint(1, len(base))) for _ in range(40)]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cases, f)
    out = subprocess.run(["node", str(ROOT / "tests" / "parity.js"), f.name], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [checks.health(c) for c in cases]
