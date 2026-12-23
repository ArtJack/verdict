"""A gate's environment does not reach the suite (VERDICT-F-93).

`verdict-run --range` exports `VERDICT_RANGE` for its tester, and `verdict-facts` reads it as
the default of `--range`. A tester that ran this suite from its own shell handed the variable
to every test, and the test that asserts a baseline without a range carries no `run_label`
went red inside every ranged gate of this repository: on 2026-12-10's branch gate, `1 failed`
with the variable set and `1 passed` without it. The suite was not red. The environment was.

The probe runs the real `conftest.py` in a fresh pytest with every variable `verdict-run`
sets for a run, and asserts none of them reached the test. `VERDICT_HOME` is not in the list
on purpose: a run points it at a scratch root, and without it a test that forgot to set its
own would resolve to the real record.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

#: What `verdict-run` exports into a run's environment, and the harness reads back.
GATE_ENV = {"VERDICT_RANGE": "HEAD~1..HEAD", "VERDICT_FACTS_PREMEASURED": "0" * 40,
            "VERDICT_LAUNCH": "a1b2c3d4e5f6", "VERDICT_ASSERTION_GAPS": "on", "VERDICT_STRICT": "1"}


def test_the_suite_does_not_see_a_ranged_gates_environment(tmp_path):
    shutil.copy(REPO / "tests" / "conftest.py", tmp_path / "conftest.py")
    (tmp_path / "test_probe.py").write_text(
        "import os\n\n\n"
        "def test_probe():\n"
        f"    leaked = sorted(n for n in {sorted(GATE_ENV)!r} if n in os.environ)\n"
        "    assert leaked == [], f'reached the test: {leaked}'\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                           "-o", "addopts=", str(tmp_path)],
                          cwd=tmp_path, env={**os.environ, **GATE_ENV}, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=120)
    assert proc.returncode == 0, (proc.stdout + proc.stderr)[-1500:]
