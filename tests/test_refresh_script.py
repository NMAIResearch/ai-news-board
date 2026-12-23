"""refresh.sh with every program replaced by a stand-in: a failed stage must show in the result."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RefreshScriptTests(unittest.TestCase):
    def refresh(self, broken=""):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copy(ROOT / "refresh.sh", root / "refresh.sh")
            tools = root / "tools"
            tools.mkdir()
            # Nothing here reaches a network, a model or a real program of the board.
            for name, body in (("python3", f'echo "ran $1" >> "{root}/ran"; [ "$1" != "{broken}" ]'),
                               ("curl", "exit 7"), ("git", "exit 128")):
                (tools / name).write_text(f"#!/bin/sh\n{body}\n")
                (tools / name).chmod(0o755)
            result = subprocess.run(["bash", str(root / "refresh.sh")], capture_output=True, text=True,
                                    timeout=30, env={"PATH": f"{tools}:{os.environ['PATH']}", "HOME": folder})
            return result, (root / "ran").read_text().split("\n")

    def test_a_clean_run_ends_well(self):
        result, _ = self.refresh()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Done.", result.stdout)

    def test_a_failed_stage_still_builds_but_ends_with_an_error_that_names_it(self):
        result, ran = self.refresh("fetch_feeds.py")
        self.assertEqual(result.returncode, 1)
        self.assertIn("ran build.py", ran)
        self.assertNotIn("Done.", result.stdout)
        self.assertIn("feed fetch failed", result.stdout.split("stage(s) failed", 1)[1])

    def test_a_failed_build_stops_the_run(self):
        result, _ = self.refresh("build.py")
        self.assertEqual(result.returncode, 1)
        self.assertIn("BUILD FAILED", result.stdout)

    def test_the_list_in_the_readme_is_what_the_script_runs(self):
        script = (ROOT / "refresh.sh").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        run = [name for name in re.findall(r"python3 (\w+\.py)", script.split("set -uo pipefail")[1])]
        listed = re.findall(r"^    python3 (\w+\.py)", readme.split("The step list below", 1)[1]
                            .split("Optional check", 1)[0], re.M)
        steps = [name for i, name in enumerate(run) if i == 0 or name != run[i - 1]]
        self.assertEqual(listed, steps)


if __name__ == "__main__":
    unittest.main()
