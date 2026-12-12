"""A13/A14 regressions: reference rejection and old false-acceptance quarantine.

Snapshot/workbook fixtures below deliberately model a pre-fix accepted record;
constructing one is not a successful acceptance by the current checker.
"""
from __future__ import annotations

import ast
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from python_source_checks import execution_reference_issues
import stage_code as STAGE
import validate_code_delivery as DELIVERY
import validate_user_execution as RECEIPT
import sync_project as SYNC
from resolve_runtime import resolve_runtime
from runtime_assurance import hydrate_project_context
from submission_requirements import reproducibility_requirements
from tests import test_solver_backend_source_closure as source_fixtures
from tests import test_solver_backends as workbook_fixtures
from tests.test_solver_backend_downstream_identity import project_fixture, package_fixture, stage_fixture
from tests.test_solver_backend_runtime_resume import legacy_primary_project
from tests.test_solver_backend_end_to_end import save_state, file_hash
from tests.test_audit_package_completeness import archive, VALIDATOR
from tests.current_receipt_fixture import deliver_stage, replace_config, run_python_stage, promote_stage
from tests.test_solver_backend_downstream_identity import record_summaries


class PythonExecutionReferenceTests(unittest.TestCase):
    def historical_workbook_state(self, fixture, entry, workbook):
        """Explicit false-acceptance setup: matching hashes do not qualify unsafe code."""
        entry.update(primary_execution_status="accepted", result_quality_status="passed",
                     solution_workbook=workbook.relative_to(fixture.root).as_posix(),
                     artifact_hashes={"solution_workbook": file_hash(workbook)},
                     validated_artifact_hashes={"solution_workbook": file_hash(workbook)})
        return fixture.state(entry)

    def check(self, text):
        return execution_reference_issues(ast.parse(text))

    def test_import_search_environment_references_and_aliases_are_unverified(self):
        cases = [
            'import sys\nsys.path.insert(0, "extras")',
            'import sys\nsys.path.append("extras")',
            'import sys\nsys.path.extend(["extras"])',
            'import sys\nsys.path = ["extras"]',
            'import sys\nsys.path[:] = ["extras"]',
            'import sys as system\nsystem.path.insert(0, "extras")',
            'from sys import path as search_path\nsearch_path.append("extras")',
            'import sys\np = sys.path\nf(p)',
            'import sys\nappend = sys.path.append\nappend("extras")',
            'import sys\ncallbacks = [sys.path.append]',
            'import sys\nsys.path += ["extras"]',
            'import sys\ndel sys.path',
            'from sys import path',
            'from sys import *',
            'import sys\nprint(sys.path)',
            'import sys\nsys.meta_path = []',
            'from sys import path_hooks as hooks',
            'import sys\nsys.path_importer_cache.clear()',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertTrue(any("导入搜索环境" in issue for issue in self.check(text)))

    def test_harmless_sys_static_imports_and_path_text_remain_supported(self):
        cases = [
            'import sys\nprint(sys.version, sys.version_info, sys.argv, file=sys.stdout)\nsys.exit(0)',
            'import sys as system\nprint(system.executable, file=system.stderr)',
            'from sys import version as runtime_version\nprint(runtime_version)',
            'from pathlib import Path\nroot = Path(__file__).resolve().parent',
            'import os\nroot = os.path.dirname(__file__)',
            '# sys.path.append("extras")\ntext = "sys.path = []"',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(self.check(text), [])

    def test_indirect_sys_namespace_cannot_hide_search_path_operations(self):
        for text in ('import sys\nsystem = sys\nsystem.path.append("extras")',
                     'import sys\ngetattr(sys, "path").append("extras")',
                     'import sys\nsys.__dict__["path"].append("extras")'):
            with self.subTest(text=text):
                self.assertTrue(any("命名空间" in issue for issue in self.check(text)))

    def test_search_environment_in_declared_helper_reaches_delivery_and_binding(self):
        fixture = source_fixtures.SolverBackendSourceClosureTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        helper = fixture.write("问题一求解/helper.py", 'import sys as system\np = system.path\n')
        source, config = fixture.source("python", "import helper", [helper])
        for issues in (STAGE.dependency_reference_issues(fixture.root, source, config),
                       DELIVERY.validate_script(fixture.root, source)[0],
                       STAGE.validate_stage_binding(fixture.root, fixture.binding(source, config),
                                                   "primary", project_backend="python", require_validated=True)):
            self.assertTrue(any("导入搜索环境" in issue and "helper.py" in issue for issue in issues))
            self.assertTrue(any("第2行" in issue for issue in issues))

    def test_hidden_search_path_helper_cannot_qualify_old_matching_receipt(self):
        fixture = workbook_fixtures.SolverBackendTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        helper = fixture.root / "extras" / "factor_helper.py"
        helper.parent.mkdir()
        helper.write_text("factor = 1\n", encoding="utf-8")
        config = fixture.config()
        source = fixture.source(config, 'import sys\nfrom pathlib import Path\n'
                                'sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extras"))\n'
                                'import factor_helper\n')
        entry = fixture.entry(source, config, accepted=True)
        state = fixture.state(entry)
        book = fixture.primary_workbook(source, config, entry["solver_execution"]["primary"]["bundle_sha256"])
        entry.update(primary_execution_status="accepted", result_quality_status="passed",
                     solution_workbook=book.relative_to(fixture.root).as_posix(),
                     artifact_hashes={"solution_workbook": file_hash(book)},
                     validated_artifact_hashes={"solution_workbook": file_hash(book)})
        save_state(fixture.root, state)
        before = deepcopy(state)
        prior_fingerprint = STAGE.stage_code_fingerprint(fixture.root, source)
        helper.write_text("factor = 2\n", encoding="utf-8")
        self.assertEqual(prior_fingerprint, STAGE.stage_code_fingerprint(fixture.root, source))
        self.assertTrue(any("导入搜索环境" in issue for issue in DELIVERY.validate_script(fixture.root, source)[0]))
        self.assertTrue(any("导入搜索环境" in issue for issue in RECEIPT.validate_one(fixture.root, book, state, False)))
        hydration = hydrate_project_context(fixture.root, question="Q1")
        self.assertNotIn("accepted_solution_workbook", hydration["verified_artifacts"])
        row = next(row for row in hydration["artifact_evidence"] if row["artifact"] == "accepted_solution_workbook")
        self.assertIn("导入搜索环境", row["reason"])
        self.assertEqual(state, before)

    def test_assignment_and_chained_callable_aliases(self):
        cases = [
            'import importlib\nload = importlib.import_module\nload("helper")',
            'from importlib import import_module\nload = import_module\nload("helper")',
            'from importlib import import_module as im\na = im\nb = a\nb("helper")',
            'import importlib as il\nload: object = il.import_module',
            'import importlib\n(load := importlib.import_module)("helper")',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertIn("新源码闭包不支持动态Python代码加载", self.check(text))

    def test_callback_container_and_default_argument_references(self):
        cases = [
            'import importlib\ncallbacks = [importlib.import_module]',
            'import importlib\ncallbacks = {"load": importlib.import_module}',
            'import importlib\nobj.loader = importlib.import_module',
            'from importlib import import_module as load\nf(load)',
            'import importlib\ndef f(load=importlib.import_module):\n    return load("helper")',
            'import importlib\ndef f():\n    return importlib.import_module',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertTrue(self.check(text))

    def test_namespace_aliases_and_reflection_fail_closed(self):
        cases = [
            'import importlib\nil = importlib\ngetattr(il, "import_module")("helper")',
            'import importlib\ngetattr(importlib, name)("helper")',
            'import importlib\nimportlib.__dict__["import_module"]("helper")',
            'import builtins\nvars(builtins)["__import__"]("helper")',
            '__builtins__["__import__"]("helper")',
            'import os\nmodule = os\nmodule.system("echo synthetic")',
            'from os import *\nf = system',
            'from subprocess import *\nf = run',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertTrue(self.check(text))

    def test_ambient_namespace_loaders_are_rejected(self):
        cases = [
            'import importlib, sys\nload = getattr(sys.modules["importlib"], "import_module")',
            'import importlib, sys\nload = getattr(sys.modules.get("importlib"), "import_module")',
            'import importlib\nload = getattr(globals()["importlib"], "import_module")',
            'import importlib\nload = getattr(locals()["importlib"], "import_module")',
            'import importlib\nload = getattr(vars()["importlib"], "import_module")',
            'from builtins import globals as namespace\ngetattr(namespace()["importlib"], "import_module")',
            'from builtins import locals as namespace\ngetattr(namespace()["importlib"], "import_module")',
            'from builtins import vars as namespace\ngetattr(namespace()["importlib"], "import_module")',
            'import builtins\nread_namespace = builtins.vars',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertTrue(self.check(text))

    def test_ordinary_object_attributes_and_static_system_metadata_remain_supported(self):
        self.assertEqual(self.check('data = vars(record)\nimport sys\nversion = sys.version_info'), [])
        self.assertEqual(self.check('from builtins import vars as attributes\ndata = attributes(record)'), [])

    def test_alternative_loaders_and_builtins_are_not_proven_sources(self):
        cases = [
            'f = __import__', 'f = eval', 'f = exec',
            'import runpy\nf = runpy.run_path',
            'from runpy import run_module as runner\nf = runner',
            'import importlib.util\nf = importlib.util.spec_from_file_location',
            'from importlib.machinery import SourceFileLoader as Loader\nf = Loader',
            'import importlib\nf = importlib.reload',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertTrue(self.check(text))

    def test_process_launch_references_are_rejected_before_aliasing(self):
        for text in ('import subprocess\nf = subprocess.run',
                     'from subprocess import run as launch\nf = launch',
                     'import os\nf = os.system', 'import os as fs\nf = fs.popen',
                     'import matlab.engine\nf = matlab.engine.start_matlab'):
            with self.subTest(text=text):
                self.assertIn("求解阶段不支持shell/跨后端进程启动", self.check(text))

    def test_sibling_import_cannot_erase_an_unsafe_origin(self):
        text = ('def unsafe():\n    from subprocess import run as action\n    f = action\n'
                'def safe():\n    from math import sin as action\n    return action(0)\n')
        self.assertTrue(self.check(text))

    def test_static_imports_numerical_aliases_and_text_are_preserved(self):
        text = ('import os.path\nfrom math import sin as wave\nimport importlib.metadata as metadata\n'
                'f = wave\nvalues = list(map(f, [0.0]))\np = os.path.join("a", "b")\n'
                'version = metadata.version("numpy")\n'
                '# load = importlib.import_module\nmessage = "eval exec import_module"\n')
        self.assertEqual(self.check(text), [])

    def test_declared_helper_and_entry_both_use_the_shared_gate(self):
        fixture = source_fixtures.SolverBackendSourceClosureTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        helper = fixture.write("问题一求解/helper.py", 'import importlib\nload = importlib.import_module\n')
        source, config = fixture.source("python", "import helper", [helper])
        self.assertTrue(STAGE.dependency_reference_issues(fixture.root, source, config))
        self.assertTrue(DELIVERY.validate_script(fixture.root, source)[0])
        self.assertTrue(STAGE.validate_stage_binding(fixture.root, fixture.binding(source, config),
                                                    "primary", require_validated=True))
        helper.write_text("from math import sqrt\ncalculate = sqrt\n", encoding="utf-8")
        source, config = fixture.source("python", "import helper", [helper])
        self.assertEqual(DELIVERY.validate_script(fixture.root, source)[0], [])
        self.assertEqual(STAGE.validate_stage_binding(fixture.root, fixture.binding(source, config),
                                                      "primary", project_backend="python", require_validated=True), [])

    def test_original_delivery_and_historical_workbook_reject_even_with_matching_hashes(self):
        fixture = workbook_fixtures.SolverBackendTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        config = fixture.config()
        source = fixture.source(config, 'import importlib\nload = importlib.import_module\n')
        entry = fixture.entry(source, config, accepted=True)
        state = fixture.state(entry)
        book = fixture.primary_workbook(source, config, entry["solver_execution"]["primary"]["bundle_sha256"])
        state = self.historical_workbook_state(fixture, entry, book)
        before = deepcopy(state)
        self.assertTrue(DELIVERY.validate_script(fixture.root, source)[0])
        for validated in (False, True):
            self.assertTrue(STAGE.validate_stage_binding(fixture.root, entry, "primary", require_validated=validated))
        self.assertTrue(any("动态Python" in row for row in RECEIPT.validate_one(fixture.root, book, state, False)))
        self.assertEqual(before, state)

    def test_ambient_namespace_references_reach_delivery_binding_and_receipts(self):
        for namespace in ('sys.modules', 'globals()', 'locals()', 'vars()'):
            with self.subTest(namespace=namespace):
                fixture = workbook_fixtures.SolverBackendTests()
                fixture.setUp()
                self.addCleanup(fixture.doCleanups)
                config = fixture.config()
                source = fixture.source(config, 'import importlib, sys\nload = getattr(' +
                                        namespace + '["importlib"], "import_module")\n')
                entry = fixture.entry(source, config, accepted=True)
                state = fixture.state(entry)
                book = fixture.primary_workbook(source, config, entry["solver_execution"]["primary"]["bundle_sha256"])
                state = self.historical_workbook_state(fixture, entry, book)
                self.assertTrue(DELIVERY.validate_script(fixture.root, source)[0])
                self.assertTrue(STAGE.validate_stage_binding(fixture.root, entry, "primary", require_validated=True))
                self.assertTrue(any("命名空间" in row for row in RECEIPT.validate_one(fixture.root, book, state, False)))

    def test_old_protocol_binding_is_not_silently_migrated(self):
        fixture = workbook_fixtures.SolverBackendTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        config = fixture.config(run_receipt_protocol_version="1.0.0")
        for body in ("import importlib\nload = importlib.import_module\n", 'import sys\nsys.path.append("extras")\n'):
            with self.subTest(body=body):
                source = fixture.source(config, body)
                entry = {"code": source.relative_to(fixture.root).as_posix(), "primary_code_sha256": file_hash(source)}
                fixture.state(entry)
                before = {path.relative_to(fixture.root): path.read_bytes()
                          for path in fixture.root.rglob("*") if path.is_file()}
                self.assertTrue(any("run_receipt_protocol_version" in issue
                    for issue in STAGE.validate_stage_binding(fixture.root, entry, "primary")))
                self.assertEqual(before, {path.relative_to(fixture.root): path.read_bytes()
                                         for path in fixture.root.rglob("*") if path.is_file()})


class PythonExecutionDownstreamTests(unittest.TestCase):
    def unchecked_archive(self, root):
        files = [path for path in root.rglob("*") if path.is_file()
                 and not {"_candidates", "submission", "__pycache__"}.intersection(path.relative_to(root).parts)
                 and not path.name.startswith(".")]
        return archive(root, files=files)

    def rebind_historical_fixture(self, root, state, stage="primary", *, unsafe=True):
        """Record bytes as an old checker could; never call it a new acceptance."""
        entry = state["subproblems"]["Q1"]
        field = "code" if stage == "primary" else "result_analysis_code"
        code = root / entry[field]
        text = code.read_text(encoding="utf-8")
        if unsafe:
            text += '\nimport importlib\nload = importlib.import_module\n'
        code.write_text(text, encoding="utf-8")
        _, config = STAGE.parse_stage_config(code)
        fingerprint = STAGE.stage_code_fingerprint(root, code, config.get("code_dependencies", []))
        entry[f"{stage}_code_sha256"] = fingerprint["entry_sha256"]
        for name in ("artifact_hashes", "validated_artifact_hashes"):
            entry.setdefault(name, {})[f"{stage}_code"] = fingerprint["entry_sha256"]
        entry["solver_execution"][stage].update(bundle_sha256=fingerprint["bundle_sha256"],
                                               validated_bundle_sha256=fingerprint["bundle_sha256"])
        save_state(root, state)
        return code, config

    def test_search_path_source_is_quarantined_by_sync_runtime_and_package_for_each_stage(self):
        for stage in ("primary", "analysis"):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                state = project_fixture(root, ("python",), analysis=True)
                entry = state["subproblems"]["Q1"]
                field = "code" if stage == "primary" else "result_analysis_code"
                code = root / entry[field]
                code.write_text(code.read_text(encoding="utf-8") + '\nimport sys\nsys.path.append("extras")\n', encoding="utf-8")
                self.rebind_historical_fixture(root, state, stage, unsafe=False)
                before = (root / "state/project_state.yaml").read_bytes()
                report = SYNC.synchronize(root)
                self.assertIn(stage + "_code_changed", [row["event"] for row in report["state_transitions"]])
                hydration = hydrate_project_context(root, question="Q1")
                artifact = "accepted_solution_workbook" if stage == "primary" else "accepted_result_analysis_workbook"
                self.assertNotIn(artifact, hydration["verified_artifacts"])
                if stage == "analysis":
                    self.assertIn("accepted_solution_workbook", hydration["verified_artifacts"])
                self.assertEqual(before, (root / "state/project_state.yaml").read_bytes())
                package_fixture(root, state)
                self.assertTrue(any("导入搜索环境" in issue for issue in reproducibility_requirements(root, state)[1]))
                with self.assertRaises(SystemExit):
                    archive(root)
                self.assertEqual(VALIDATOR.validate_package(root, self.unchecked_archive(root))["status"], "failed")

    def test_sync_read_and_write_invalidate_without_rebinding(self):
        for stage in ("primary", "analysis"):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                state = project_fixture(root, ("python",), analysis=True)
                self.rebind_historical_fixture(root, state, stage)
                expected = deepcopy(state["subproblems"]["Q1"])
                before = (root / "state/project_state.yaml").read_bytes()
                report = SYNC.synchronize(root)
                self.assertEqual(before, (root / "state/project_state.yaml").read_bytes())
                self.assertIn(stage + "_code_changed", [row["event"] for row in report["state_transitions"]])
                SYNC.synchronize(root, write=True)
                after = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))["subproblems"]["Q1"]
                # Execution is historical evidence; quality + typed stale govern
                # current consumability under the existing transition Authority.
                quality = "result_quality_status" if stage == "primary" else "result_analysis_status"
                self.assertEqual(after[quality], "pending")
                layer = "solution_workbook" if stage == "primary" else "result_analysis_workbook"
                self.assertIn(layer, after["stale_layers"])
                for field in ("solver_execution", "primary_code_sha256", "analysis_code_sha256", "validated_artifact_hashes"):
                    self.assertEqual(after[field], expected[field])
                if stage == "analysis":
                    self.assertEqual(after["primary_execution_status"], "accepted")
                else:
                    self.assertNotEqual(after["analysis_execution_status"], "accepted")

    def test_reproducibility_package_rejects_old_unsafe_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = project_fixture(root, ("python",))
            self.rebind_historical_fixture(root, state)
            package_fixture(root, state)
            self.assertTrue(any("动态Python" in row for row in reproducibility_requirements(root, state)[1]))
            with self.assertRaises(SystemExit):
                archive(root)
            report = VALIDATOR.validate_package(root, self.unchecked_archive(root))
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("动态Python" in row for row in report["issues"]))

    def test_static_helper_complete_package_passes_but_missing_helper_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = project_fixture(root, ("python",))
            entry = state["subproblems"]["Q1"]
            code = root / entry["code"]
            _, config = STAGE.parse_stage_config(code)
            helper = code.parent / "helper.py"
            helper.write_text("FACTOR = 1.0\n", encoding="utf-8")
            relative = helper.relative_to(root).as_posix()
            config["code_dependencies"].append({"path": relative, "sha256": file_hash(helper)})
            source = code.read_text(encoding="utf-8").replace("from stage_run import StageRun",
                "from stage_run import StageRun\nimport helper")
            source = source.replace("solution = right_hand_side / coefficient",
                                    "solution = right_hand_side / coefficient * helper.FACTOR")
            self.assertIn("* helper.FACTOR", source)
            code.write_text(replace_config(source, config), encoding="utf-8", newline="\n")
            state["project"]["current_phase"] = "solve_validate"
            save_state(root, state)
            deliver_stage(root, code)
            candidate = run_python_stage(root, code, {"model": root / "input.json"})
            issues, _, state = promote_stage(root, candidate)
            self.assertEqual(issues, [])
            state["subproblems"]["Q1"].update(
                result_analysis_status="not_required",
                result_analysis_requirement_reason="The unchanged exact scalar equation needs no additional analysis")
            record_summaries(root, state)
            entry = state["subproblems"]["Q1"]
            package_fixture(root, state)
            required, issues = reproducibility_requirements(root, state)
            self.assertEqual(issues, [])
            self.assertIn(relative, required)
            self.assertEqual(VALIDATOR.validate_package(root, archive(root))["status"], "passed")
            report = VALIDATOR.validate_package(root, archive(root, omit=[relative]))
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("helper.py" in row for row in report["issues"]))
            helper.write_text("FACTOR = 2.0\n", encoding="utf-8")
            self.assertTrue(STAGE.validate_stage_binding(root, entry, "primary", require_validated=True))

    def test_runtime_does_not_promote_old_unsafe_primary_to_analysis(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            legacy_primary_project(root, analysis_backend="python")
            state = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
            fixture = workbook_fixtures.SolverBackendTests()
            fixture.root = root
            config = fixture.config()
            fixture.source(config, "import importlib\nload = importlib.import_module\n")
            entry = state["subproblems"]["Q1"]
            entry["solver_execution"]["primary"] = {"backend": "python", "selection_reason": "historical fixture"}
            self.rebind_historical_fixture(root, state, unsafe=False)
            before = (root / "state/project_state.yaml").read_bytes()
            plan = resolve_runtime("result_analysis", project_root=root, question="Q1", solver_backend="auto")
            self.assertNotIn("modules/03_result_analysis.md", plan["modules"])
            self.assertIn("modules/03_solve_validate.md", plan["modules"])
            self.assertIn("historical numerical declarations require explicit project migration",
                          json.dumps(plan, ensure_ascii=False))
            code = root / entry["code"]
            _, config = STAGE.parse_stage_config(code)
            self.assertTrue(any("动态Python" in issue for issue in
                                STAGE.dependency_reference_issues(root, code, config)))
            self.assertEqual(before, (root / "state/project_state.yaml").read_bytes())


if __name__ == "__main__":
    unittest.main()
