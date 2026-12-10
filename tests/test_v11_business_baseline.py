"""Run the maintenance CLI through standard regression discovery."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BusinessBaselineTests(unittest.TestCase):
    def test_non_plot_cli_preserves_controls_and_holdout_order(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tests/v11_business_baseline.py"), "--without-plot"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1"}, timeout=600,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        cases = json.loads(result.stdout)["cases"]
        self.assertEqual(set(cases), {f"{i:02d}" for i in range(1, 15) if i != 10})
        for case, observation in cases.items():
            with self.subTest(case=case):
                self.assertEqual(observation["control_mismatches"], [])
        self.assertEqual(cases["07"]["observed"], {"holdout_last": 16, "holdout_first": 16})
        self.assertEqual(cases["07"]["target_mismatches"], [])


if __name__ == "__main__":
    unittest.main()
