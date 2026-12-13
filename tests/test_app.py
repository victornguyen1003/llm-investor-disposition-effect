"""Streamlit app smoke tests (plan §4.5): every page opens without exceptions on dummy data, and
on a fresh checkout with no results at all."""
import os
import shutil
import subprocess
import sys
import textwrap

import pytest

from llm_investors.paths import ROOT

APP = str(ROOT / "src" / "llm_investors" / "app" / "streamlit_app.py")
PAGES = ["1. Overview", "2. Setup", "3. Design", "4. Prompt explorer", "5. Calibration",
         "6. Live progress", "7. Run inspector", "8. Dataset", "9. Results: RQ1",
         "10. Results: RQ2", "11. Results: RQ3", "12. Interpretation",
         "13. Prompt Design Guide", "14. Methods and limitations"]

SCRIPT = textwrap.dedent("""
    import sys
    from streamlit.testing.v1 import AppTest
    app, show_test, pages = sys.argv[1], sys.argv[2] == "1", sys.argv[3:]
    failed = []
    for page in pages:
        at = AppTest.from_file(app, default_timeout=120)
        at.run()
        if show_test:
            at.sidebar.checkbox[0].check().run()
            at.sidebar.selectbox[0].set_value("final_gpt-6-luna_A_dummy").run()
        at.sidebar.radio[0].set_value(page).run()
        if at.exception:
            failed.append((page, [e.message for e in at.exception]))
    print("FAILED", failed) if failed else print("OK")
    sys.exit(1 if failed else 0)
""")


def _run(root, show_test):
    env = {**os.environ, "LLM_INVESTORS_ROOT": str(root)}
    r = subprocess.run([sys.executable, "-c", SCRIPT, APP, "1" if show_test else "0", *PAGES],
                       capture_output=True, text=True, env=env, timeout=900)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]


@pytest.mark.skipif(not (ROOT / "results" / "final_gpt-6-luna_A_dummy").exists(),
                    reason="run the dummy stages first (run-final --stage A --backend dummy)")
def test_every_page_on_dummy_data():
    _run(ROOT, True)


def test_every_page_on_fresh_checkout(tmp_path):
    for d in ("config", "docs", "data"):
        if (ROOT / d).exists():
            shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("raw"))
    for f in ("README.md", "AI_USE_LOG.md"):
        if (ROOT / f).exists():
            shutil.copy(ROOT / f, tmp_path / f)
    _run(tmp_path, False)
