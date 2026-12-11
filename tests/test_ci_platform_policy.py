from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / ".github/workflows/ci.yml"
OPTIMIZATION = ROOT / ".github/workflows/optimization-baseline.yml"
TARGETED_PATTERNS = (
    "-p test_optimization_baseline.py",
    "-p test_reading_plan.py",
    "-p test_v10270_runtime_measurement.py",
)


class TestCiPlatformPolicy(unittest.TestCase):
    def test_full_unittest_only_runs_in_two_windows_version_shard_groups(self):
        full_jobs = []
        workflows = sorted({*ROOT.glob(".github/workflows/*.yml"), *ROOT.glob(".github/workflows/*.yaml")})
        for workflow in workflows:
            jobs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
            for job_id, job in jobs.items():
                commands = "\n".join(str(step.get("run", "")) for step in job.get("steps", []))
                for line in commands.splitlines():
                    shard_run = "scripts/ci_unittest.py run" in line and "--modules" not in line
                    if not shard_run and "python -m unittest discover -s tests" not in line:
                        continue
                    pattern = re.search(r"(?:^|\s)-p\s+['\"]?([^'\"\s]+)", line)
                    if pattern and pattern.group(1) != "test_*.py":
                        continue
                    self.assertEqual(job["runs-on"], "windows-latest", (workflow.name, job_id, line))
                    full_jobs.append((workflow.name, job_id))
        self.assertEqual(full_jobs, [("ci.yml", "unit-matrix-shards"), ("ci.yml", "windows-unit-shards")])

    def test_optimization_characterization_uses_windows_314_and_targeted_tests(self):
        jobs = yaml.safe_load(OPTIMIZATION.read_text(encoding="utf-8"))["jobs"]
        self.assertEqual(jobs["source_snapshot"]["runs-on"], "ubuntu-latest")
        characterize = jobs["characterize"]
        self.assertEqual(characterize["runs-on"], "windows-latest")
        setup = next(step for step in characterize["steps"]
                     if step.get("uses", "").startswith("actions/setup-python@"))
        self.assertEqual(setup["with"]["python-version"], "3.14")
        commands = "\n".join(str(step.get("run", "")) for step in characterize["steps"])
        unittest_lines = [line.strip() for line in commands.splitlines()
                          if "python -m unittest" in line]
        # The characterization job may run only these three bounded test files.
        # A full discovery belongs exclusively to the Windows version shards.
        self.assertCountEqual(
            unittest_lines,
            [f"python -m unittest discover -s tests {pattern}" for pattern in TARGETED_PATTERNS],
        )
        steps = characterize["steps"]
        rehearsal = next(step for step in steps
                         if "v12_release_rehearsal.py" in step.get("run", ""))
        g6 = next(step for step in steps
                  if "tests/g6a_blocked_diagnostic_probe.py" in step.get("run", ""))
        self.assertGreater(steps.index(rehearsal), steps.index(g6))
        self.assertEqual(rehearsal["env"]["V12_SOURCE_SHA"],
                         "${{ github.event.pull_request.head.sha || github.sha }}")
        self.assertIn("287b4ed0f8a2185750872cd181a2b5674070b9ed", rehearsal["run"])
        self.assertIn("--candidate-sha $env:V12_SOURCE_SHA", rehearsal["run"])
        upload = next(step for step in steps
                      if step.get("with", {}).get("name") == "v12-release-rehearsal-3.14")
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["if-no-files-found"], "error")
        self.assertTrue(upload["with"]["include-hidden-files"])


if __name__ == "__main__":
    unittest.main()
