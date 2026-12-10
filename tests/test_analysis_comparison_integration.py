"""Real quadratic/linear solves with candidate and comparison boundary faults."""
from copy import deepcopy
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
for directory in (ROOT, ROOT / "scripts"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
import analysis_comparison_gate as gate
import execution_protocol as protocol
import runtime_assurance as runtime
import state_transitions as transitions
import sync_project as sync
from tests import test_user_execution_contract as legacy
from tests import analysis_comparison_smoke as smoke
from tests import reading_plan_cases
from tests.current_receipt_fixture import run_python_stage, promote_stage, load_state

CONTRACT = yaml.safe_load((ROOT / "core/state_transition_contract.yaml").read_text(encoding="utf-8"))

ORDINARY_SOURCE = '''
def analysis_tables(primary, config, payload):
    tables = comparison_tables(primary, config, payload)
    tables["结论稳定性汇总"][0].append("主张处置")
    for row in tables["结论稳定性汇总"][1:]:
        row.append("support" if row[3] else "reject")
    for plan in config["ordinary_experiments"]:
        method, identifier = plan["method"], plan["id"]
        scales = [0.8, 1.2] if method == "参数敏感性" else [2.0]
        outcomes = []
        for scale in scales:
            _, prediction, residual = fit_polynomial(payload["train_t"], [y * scale for y in payload["train_y"]], 2, "QR", payload["evaluation_t"])
            outcomes.append((prediction[holdout_index(payload)], residual))
        kept = all(residual <= config["tolerance"] for _, residual in outcomes)
        tables["分析设计"].append(["训练尺度", plan["target"], method, "留出预测", "拟合残差不超容差", identifier])
        tables["结论稳定性汇总"].append([plan["claim"], method, str(scales), kept, identifier, method, "support" if kept else "reject"])
        if method == "参数敏感性":
            tables[method] = [["参数", "基准值", "变化值", "结果指标", "检验ID", "观测状态"],
                *[["训练y尺度", 1.0, scale, value, identifier, "completed"] for scale, (value, _) in zip(scales, outcomes)]]
        else:
            tables[method] = [["场景", "变化条件", "结果指标", "是否可行", "检验ID", "观测状态"],
                *[["训练y翻倍", scale, value, residual <= config["tolerance"], identifier, "completed"] for scale, (value, residual) in zip(scales, outcomes)]]
    return tables
'''


class ComparisonIntegrationTests(unittest.TestCase):
    def test_resolver_without_workbook_dependencies_preserves_inactive_qualification(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            reading_plan_cases.build_project(ROOT, project, "current")
            program = """
import importlib.abc
from pathlib import Path
import sys

class BlockWorkbookDependencies(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'openpyxl', 'claim_workbook'}:
            raise ModuleNotFoundError('workbook dependency requested by an inactive route: ' + fullname)

sys.meta_path.insert(0, BlockWorkbookDependencies())
sys.path.insert(0, str(Path(sys.argv[1]) / 'scripts'))
from resolve_runtime import resolve_runtime
from runtime_assurance import hydrate_project_context
plain = resolve_runtime('model_selection', objective='optimization', structures=[])
assert plain['task_code_execution_allowed'] is False
project = Path(sys.argv[2])
assert 'claim_workbook' not in sys.modules
assert 'openpyxl' not in sys.modules
"""
            completed = subprocess.run([sys.executable, "-c", program, str(ROOT), str(project)],
                                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    @staticmethod
    def accept(root, workbook, state):
        issues, _, persisted = promote_stage(root, workbook)
        def reload_into(target, source):
            for key in set(target) - set(source):
                del target[key]
            for key, value in source.items():
                if isinstance(value, dict) and isinstance(target.get(key), dict):
                    reload_into(target[key], value)
                else:
                    target[key] = value
        reload_into(state, persisted)
        return issues

    def project(self, root, *, ordinary_methods=(), model_upstream=None):
        fixture = legacy.UserExecutionContractTests()
        state = smoke.prepare_project(root, "python")

        def bind_upstream():
            if model_upstream is None:
                return
            from tests.test_v900_semantic_governance import framework

            question = model_upstream["question"]
            digest = smoke.semantic_identity.semantic_identity_hash(model_upstream)
            state["subproblems"]["Q1"]["depends_on"] = deepcopy(smoke.model_identity()["dependencies"])
            state["subproblems"][question] = {
                "status": "designed", "classification": {"objective": "optimization", "structures": []},
                "capabilities": {}, "depends_on": [],
                "semantic_identity_schema_version": "1.0.0", "semantic_revision": 1,
                "validated_semantic_revision": 1, "approved_semantic_revision": 1,
                "semantic_identity_hash": digest, "validated_semantic_identity_hash": digest,
                "approved_semantic_identity_hash": digest, "semantic_change_categories": ["objective"],
                "model_challenge_status": "passed", "human_model_approval_status": "approved",
            }
            with (root / "模型论文框架.md").open("a", encoding="utf-8") as stream:
                stream.write(framework(model_upstream, question=question))
            fixture.write_state(root, state)

        bind_upstream()
        primary_code, config = smoke.instantiate(root, "python", "primary", state)
        self.assertEqual(legacy.CODE.validate_script(root, primary_code, "primary")[0], [])
        legacy.CODE.update_state(root, config, primary_code)
        candidate = run_python_stage(root, primary_code, {"model": "input.json"})
        issues, primary, state = promote_stage(root, candidate)
        self.assertEqual(issues, [])
        plan_hash = smoke.activate_comparison(root, state, "python")
        bind_upstream()  # The comparison author rewrites Q1's complete framework section.
        entry = state["subproblems"]["Q1"]
        plan_hash = gate.COMPARISON.plan_sha256(entry["analysis_comparison"])
        entry["analysis_methods"].extend(ordinary_methods)
        fixture.write_state(root, state)
        updates = ({"ordinary_experiments": fixture.ordinary_experiments(ordinary_methods)} if ordinary_methods else {})
        code, config = smoke.instantiate(root, "python", "analysis", state, plan_hash, config_overrides=updates)
        if ordinary_methods:
            source = code.read_text(encoding="utf-8")
            source = source.replace("def analysis_tables(", "def comparison_tables(", 1)
            source = source.replace('if __name__ == "__main__":', ORDINARY_SOURCE + '\nif __name__ == "__main__":')
            code.write_text(source, encoding="utf-8")
        issues, parsed = legacy.CODE.validate_script(root, code, "analysis")
        self.assertEqual(issues, [], issues)
        legacy.CODE.update_state(root, parsed, code)
        state = fixture.read_state(root)
        entry = state["subproblems"]["Q1"]
        for index, check in enumerate(entry["analysis_comparison"]["checks"], 1):
            check["disposition_ref"] = f"E{index}"
        entry["analysis_evidence_dispositions"] = [
            {"id": f"E{index}", "status": "current", "target_claim": check["target_claim"],
             "disposition": "support", "method_or_source": check["kind"],
             "key_finding": "Actual declared QR/SVD predictions meet the predeclared threshold",
             "required_action": "Use this fixture claim", "paper_or_figure_anchor": "fixture:only"}
            for index, check in enumerate(entry["analysis_comparison"]["checks"], 1)]
        fixture.write_state(root, state)
        workbook = run_python_stage(root, code, {"model": "input.json"})
        return fixture, state, code, workbook, primary

    def test_overlay_requires_analysis_source_protocol_and_exact_echo(self):
        good = {"stage": "analysis", "run_receipt_protocol_version": "2.0.0", "analysis_comparison_plan_sha256": "a" * 64}
        receipt = {**good, "run_receipt_version": "2.0.0"}
        self.assertEqual(protocol.comparison_receipt_issues(receipt, good), [])
        for mutation in ({"stage": "primary"}, {"analysis_comparison_plan_sha256": "invalid"},
                         {"analysis_comparison_plan_sha256": "b" * 64}, {"run_receipt_version": "1.0.0"}):
            self.assertTrue(protocol.comparison_receipt_issues(receipt | mutation, good))
        self.assertTrue(protocol.current_format_issues({"analysis_comparison_protocol_version": "1.0.0"}))

    def test_inactive_current_analysis_preserves_native_legacy_artifact_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            reading_plan_cases.build_project(ROOT, root, "current")
            state = yaml.safe_load((root / "state/project_state.yaml").read_text(encoding="utf-8"))
            entry = state["subproblems"]["Q1"]
            self.assertEqual(entry["result_analysis_workbook"],
                             "问题一求解/问题一结果深化分析.xlsx")
            report = gate.inspect_gate(root, state, "Q1", boundary="current")
            self.assertFalse(report["enabled"])
            self.assertEqual(report["issues"], [], report)
            qualified = runtime.hydrate_project_context(root, "Q1")
            self.assertIn("validated_results", qualified["verified_artifacts"], qualified["artifact_evidence"])

    def test_candidate_accepts_without_accepted_analysis_qualification(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, state, _, workbook, primary = self.project(root)
            baseline = primary.read_bytes()
            self.assertNotEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")
            # A forbidden candidate -> Sources.qualify -> accepted-analysis loop would call hydrate.
            with patch.object(runtime, "hydrate_project_context", side_effect=AssertionError("candidate acceptance loop")):
                self.assertEqual(self.accept(root, workbook, state), [])
            self.assertEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")
            self.assertEqual(primary.read_bytes(), baseline)

    def test_copied_baseline_and_missing_required_comparison_cannot_pass(self):
        for case in ("copied_baseline", "missing_algorithm"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                _, state, _, workbook, _ = self.project(root)
                book = openpyxl.load_workbook(workbook)
                if case == "copied_baseline":
                    book["多模型检验"]["I2"] = 17.0
                    book["多模型检验"]["L2"] = -6.0
                else:
                    del book["同模型多算法检验"]
                book.save(workbook)
                self.assertTrue(self.accept(root, workbook, state))
                self.assertNotEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")

    def test_current_primary_tamper_during_evidence_check_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, state, _, workbook, primary = self.project(root)
            original = gate.COMPARISON.inspect_evidence
            def tamper(*args, **kwargs):
                report = original(*args, **kwargs)
                primary.write_bytes(primary.read_bytes() + b"changed-after-selection")
                return report
            with patch.object(gate.COMPARISON, "inspect_evidence", side_effect=tamper):
                with self.assertRaises((ValueError, RuntimeError)):
                    self.accept(root, workbook, state)
            self.assertNotEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")

    def test_current_analysis_replacement_after_artifact_hash_read_cannot_qualify(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture, state, _, workbook, _ = self.project(root)
            self.assertEqual(self.accept(root, workbook, state), [])
            workbook = root / state["subproblems"]["Q1"]["result_analysis_workbook"]
            fixture.write_state(root, state)
            replacement = io.BytesIO()
            book = openpyxl.load_workbook(workbook)
            book.properties.description = "Synthetic replacement after the accepted artifact hash read"
            book.save(replacement)
            book.close()
            original = runtime._file_evidence

            def replace_after_hash(*args, **kwargs):
                row = original(*args, **kwargs)
                if kwargs.get("artifact") == "accepted_result_analysis_workbook":
                    self.assertEqual(row["status"], "verified")
                    workbook.write_bytes(replacement.getvalue())
                return row

            with patch.object(runtime, "_file_evidence", side_effect=replace_after_hash):
                qualified = runtime.hydrate_project_context(root, "Q1")
            analysis = next(row for row in qualified["artifact_evidence"]
                            if row["artifact"] == "accepted_result_analysis_workbook")
            self.assertEqual(analysis["status"], "not_accepted")
            self.assertIn("analysis bytes differ from the accepted analysis workbook", analysis["reason"])
            self.assertNotIn("validated_results", qualified["verified_artifacts"])
            self.assertIn("accepted_solution_workbook", qualified["verified_artifacts"])

    def test_delivery_primary_replacement_after_prerequisite_read_cannot_commit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, _, code, _, primary = self.project(root)
            before_state = (root / "state/project_state.yaml").read_bytes()
            _, config = gate.stage_code.parse_stage_config(code)
            original = gate.COMPARISON.inspect_plan
            replaced = False

            def replace_after_plan(*args, **kwargs):
                nonlocal replaced
                report = original(*args, **kwargs)
                if not replaced:
                    primary.write_bytes(primary.read_bytes() + b"changed-after-primary-prerequisite")
                    replaced = True
                return report

            with patch.object(gate.COMPARISON, "inspect_plan", side_effect=replace_after_plan):
                with self.assertRaisesRegex(ValueError, "baseline bytes differ from the accepted primary workbook"):
                    legacy.CODE.update_state(root, config, code)
            self.assertTrue(replaced)
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before_state)

    def test_current_caller_cannot_register_replacement_by_forging_accepted_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture, state, _, workbook, _ = self.project(root)
            self.assertEqual(self.accept(root, workbook, state), [])
            workbook = root / state["subproblems"]["Q1"]["result_analysis_workbook"]
            fixture.write_state(root, state)
            captured = deepcopy(state)
            self.assertEqual(gate.inspect_gate(root, state, "Q1", boundary="current")["issues"], [])
            book = openpyxl.load_workbook(workbook)
            book.properties.description = "Unaccepted replacement with caller-forged accepted SHA"
            book.save(workbook)
            book.close()
            state["subproblems"]["Q1"]["validated_artifact_hashes"]["result_analysis_workbook"] = (
                hashlib.sha256(workbook.read_bytes()).hexdigest())
            gate.assert_authorization_context(state, captured, "Q1")
            current = gate.inspect_gate(root, state, "Q1", boundary="current")
            self.assertIn("comparison caller analysis accepted hash differs from captured State", current["issues"])
            self.assertIn("comparison analysis bytes differ from the accepted analysis workbook", current["issues"])
            # Candidate receipt validation retains the coordinator's legitimate batch-output contract.
            self.assertEqual(gate.inspect_gate(root, state, "Q1", boundary="receipt")["issues"], [])

    def test_delivery_caller_cannot_override_captured_primary_accepted_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, state, code, _, primary = self.project(root)
            captured = deepcopy(state)
            primary.write_bytes(primary.read_bytes() + b"unaccepted-primary-replacement")
            state["subproblems"]["Q1"]["validated_artifact_hashes"]["solution_workbook"] = (
                hashlib.sha256(primary.read_bytes()).hexdigest())
            gate.assert_authorization_context(state, captured, "Q1")
            report = gate.inspect_gate(root, state, "Q1", boundary="delivery", code_path=code)
            self.assertIn("comparison caller primary accepted hash differs from captured State", report["issues"])
            self.assertIn("comparison baseline bytes differ from the accepted primary workbook", report["issues"])

    def test_new_sheet_without_registry_is_strict_activation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture, state, _, workbook, _ = self.project(root)
            entry = state["subproblems"]["Q1"]
            entry.pop("analysis_comparison")
            entry["analysis_methods"] = ["参数敏感性"]
            fixture.write_state(root, state)
            self.assertTrue(gate.workbook_present(workbook))
            self.assertTrue(self.accept(root, workbook, state))
            self.assertNotEqual(entry["analysis_execution_status"], "accepted")

    def test_decoded_receipt_markers_activate_without_new_tables_or_source_markers(self):
        for encoding in ("numeric_entities", "rich_text"):
            with self.subTest(encoding=encoding), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                fixture = legacy.UserExecutionContractTests()
                fixture.accept_primary(root, fixture.make_project(root))
                fixture.activate_analysis(root)
                code = fixture.make_analysis_code(root)
                issues, config = legacy.CODE.validate_script(root, code, "analysis")
                self.assertEqual(issues, [])
                legacy.CODE.update_state(root, config, code)
                state = fixture.read_state(root)
                workbook = fixture.make_analysis_workbook(root, code)
                self.assertEqual(self.accept(root, workbook, state), [])
                workbook = root / state["subproblems"]["Q1"]["result_analysis_workbook"]
                book = openpyxl.load_workbook(workbook)
                for field, value in zip(protocol.COMPARISON_FIELDS, ("a" * 64,)):
                    book["运行配置"].append([field, value])
                book.save(workbook)
                book.close()
                output = io.BytesIO()
                with zipfile.ZipFile(workbook) as source, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
                    for name in source.namelist():
                        raw = source.read(name)
                        if name.startswith("xl/worksheets/"):
                            for field in protocol.COMPARISON_FIELDS:
                                key = field.encode("utf-8")
                                if encoding == "numeric_entities":
                                    raw = raw.replace(key, "".join(f"&#{ord(char)};" for char in field).encode("ascii"))
                                else:
                                    split = len(field) // 2
                                    runs = (f"<r><t>{field[:split]}</t></r><r><t>{field[split:]}</t></r>").encode("ascii")
                                    raw = raw.replace(b"<t>" + key + b"</t>", runs)
                        self.assertFalse(any(field.encode("utf-8") in raw for field in protocol.COMPARISON_FIELDS))
                        target.writestr(name, raw)
                workbook.write_bytes(output.getvalue())
                receipt, issues = legacy.RECEIPT.configuration_map(workbook)
                self.assertEqual(issues, [])
                self.assertEqual(receipt[protocol.COMPARISON_FIELDS[0]], "a" * 64)
                digest = hashlib.sha256(workbook.read_bytes()).hexdigest()
                entry = state["subproblems"]["Q1"]
                for registry in ("artifact_hashes", "validated_artifact_hashes"):
                    entry[registry]["result_analysis_workbook"] = digest
                fixture.write_state(root, state)
                (root / "模型论文框架.md").write_text(
                    "# 模型论文框架\n\n### Q1：第一问\n#### 结果摘要\nSynthetic legacy accepted analysis.\n",
                    encoding="utf-8")
                self.assertFalse(gate.present(entry, config=config))
                with patch.object(openpyxl, "load_workbook", side_effect=AssertionError("probe must not use openpyxl")):
                    self.assertTrue(gate.workbook_present(workbook))
                report = gate.inspect_gate(root, state, "Q1", boundary="current")
                self.assertTrue(report["enabled"])
                self.assertIn("comparison activation is missing its complete registry/method/protocol binding", report["issues"])

    def test_separate_cell_fragments_do_not_activate_legacy_workbook(self):
        with tempfile.TemporaryDirectory() as temporary:
            workbook = Path(temporary) / "separate-fragments.xlsx"
            book = openpyxl.Workbook()
            for field in protocol.COMPARISON_FIELDS:
                split = len(field) // 2
                book.active.append([field[:split], field[split:]])
            book.save(workbook)
            book.close()
            with patch.object(openpyxl, "load_workbook", side_effect=AssertionError("probe must not use openpyxl")):
                self.assertFalse(gate.workbook_present(workbook))

    def test_required_item_cannot_be_waived_by_not_required_reason(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture, state, code, workbook, _ = self.project(root)
            entry = state["subproblems"]["Q1"]
            entry.update(result_analysis_status="not_required", result_analysis_requirement_reason="A nonempty reason")
            fixture.write_state(root, state)
            before = deepcopy(state)
            self.assertTrue(gate.inspect_gate(root, state, "Q1", boundary="plan")["issues"])
            self.assertTrue(legacy.CODE.validate_script(root, code, "analysis")[0])
            self.assertTrue(self.accept(root, workbook, state))
            self.assertEqual(state, before)

    def test_read_set_exists_without_optional_a2_b2_or_c(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, state, code, workbook, primary = self.project(root)
            entry = state["subproblems"]["Q1"]
            self.assertNotIn("implementation_conformance_policy", entry)
            self.assertNotIn("claim_consumption_policy", state["paper_framework"])
            self.assertNotIn("review_receipt_policy", state)
            report = gate.inspect_gate(root, state, "Q1", boundary="receipt", workbook=workbook)
            self.assertEqual(report["issues"], [], report)
            observed = report["observed_sources"]
            for path in (code, workbook, primary, root / "input.json", root / "模型论文框架.md", root / "state/project_state.yaml"):
                relative = path.resolve().relative_to(root.resolve()).as_posix()
                self.assertEqual(observed["project"][relative], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertIn("scripts/analysis_comparison.py", observed["skill"])
            self.assertIn("templates/code/hsk_pipeline/workbook_validation.py", observed["skill"])
            delivery = gate.inspect_gate(root, state, "Q1", boundary="delivery", code_path=code)
            self.assertEqual(delivery["issues"], [], delivery)
            self.assertEqual(delivery["observed_sources"]["project"][primary.resolve().relative_to(root.resolve()).as_posix()],
                             hashlib.sha256(primary.read_bytes()).hexdigest())
            self.assertNotIn(workbook.resolve().relative_to(root.resolve()).as_posix(), delivery["observed_sources"]["project"])

    def test_comparison_uses_captured_upstream_revision_when_caller_supplies_old_state(self):
        from tests.test_v900_semantic_governance import identity_payload

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            upstream = dict(identity_payload(), question="Q2")
            original_identity = smoke.model_identity

            def dependent_identity(degree=2):
                payload = original_identity(degree)
                payload["dependencies"] = [{"question": "Q2", "kind": "model"}]
                return payload

            # Author both SIBs before the real primary/analysis fixture execution.
            with patch.object(smoke, "model_identity", side_effect=dependent_identity):
                fixture, state, _, _, _ = self.project(root, model_upstream=upstream)
            self.assertEqual(gate.inspect_gate(root, state, "Q1", boundary="plan")["issues"], [])
            caller = deepcopy(state)
            state["subproblems"]["Q2"]["semantic_revision"] = 2
            fixture.write_state(root, state)
            issues = gate.inspect_gate(root, caller, "Q1", boundary="plan")["issues"]
            self.assertTrue(any("Q2" in issue and "validated_semantic_revision" in issue for issue in issues), issues)

    def test_authorization_context_rejects_retired_fields_instead_of_dropping_them(self):
        from tests.test_v900_semantic_identity_binding import structured_question

        state = {"subproblems": {"Q1": structured_question()}}
        expected = deepcopy(state)
        self.assertEqual(gate.authorization_context(state, "Q1")["question"]["semantic_identity_hash"],
                         state["subproblems"]["Q1"]["semantic_identity_hash"])
        for field in ("semantic_hash", "validated_semantic_hash", "approved_semantic_hash"):
            for value in (None, "", state["subproblems"]["Q1"]["semantic_identity_hash"]):
                with self.subTest(field=field, value=value):
                    forged = deepcopy(state)
                    forged["subproblems"]["Q1"][field] = value
                    before = deepcopy(forged)
                    with self.assertRaisesRegex(ValueError, field + ".*已退役"):
                        gate.authorization_context(forged, "Q1")
                    with self.assertRaises(ValueError):
                        gate.assert_authorization_context(forged, forged, "Q1")
                    self.assertEqual(forged, before)
        self.assertEqual(state, expected)

    def test_captured_state_duplicate_cannot_hide_retired_fields_at_comparison_gate(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, state, _, _, _ = self.project(root)
            path = root / "state/project_state.yaml"
            original = path.read_text(encoding="utf-8")
            path.write_text("subproblems: {Q1: {semantic_hash: old}}\n" + original, encoding="utf-8")
            before = path.read_bytes()
            report = gate.inspect_gate(root, state, "Q1", boundary="plan")
            self.assertTrue(any("subproblems" in issue and "duplicate" in issue for issue in report["issues"]), report)
            self.assertEqual(path.read_bytes(), before)

    def test_caller_cannot_forge_captured_scope_approval_or_permissions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture, state, _, workbook, _ = self.project(root)
            captured = deepcopy(state)
            captured["subproblems"]["Q1"]["human_model_approval_status"] = "awaiting_model_approval"
            fixture.write_state(root, captured)
            before = deepcopy(state)
            issues = gate.inspect_gate(root, state, "Q1", boundary="receipt", workbook=workbook)["issues"]
            self.assertTrue(any("authorization context differs" in issue for issue in issues), issues)
            self.assertEqual(state, before)
            self.assertTrue(legacy.RECEIPT.promote_candidate(root, workbook, write=True))
            self.assertNotEqual(load_state(root)["subproblems"]["Q1"]["analysis_execution_status"], "accepted")
            for field, value in (("analysis_methods", []), ("analysis_comparison", {}), ("analysis_evidence_dispositions", []),
                                 ("approved_semantic_revision", 2), ("approved_semantic_identity_hash", "b" * 64)):
                forged = deepcopy(state)
                forged["subproblems"]["Q1"][field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    gate.assert_authorization_context(forged, state, "Q1")
            for field, value in (("execution", {"solver_backend": "matlab"}), ("review_receipt_policy", {}), ("review_receipts", {})):
                forged = deepcopy(state)
                forged[field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    gate.assert_authorization_context(forged, state, "Q1")

    def test_primary_then_analysis_receipt_batch_allows_execution_updates(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture, state, _, workbook, primary = self.project(root)
            entry = state["subproblems"]["Q1"]
            self.assertEqual(load_state(root)["subproblems"]["Q1"]["primary_execution_status"], "accepted")
            self.assertEqual(self.accept(root, workbook, state), [])
            persisted = load_state(root)["subproblems"]["Q1"]
            self.assertEqual(persisted["analysis_execution_status"], "accepted")
            self.assertEqual(persisted["validated_artifact_hashes"]["solution_workbook"], hashlib.sha256(primary.read_bytes()).hexdigest())

    def test_candidate_budget_rejects_before_openpyxl_or_acceptance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, state, _, workbook, _ = self.project(root)
            output = io.BytesIO()
            with zipfile.ZipFile(workbook) as source, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as destination:
                for name in source.namelist():
                    raw = source.read(name)
                    if name == "xl/worksheets/sheet1.xml":
                        raw = raw.replace(b'r="A1"', b'r="ZZ1"', 1)
                    destination.writestr(name, raw)
            workbook.write_bytes(output.getvalue())
            with patch.object(openpyxl, "load_workbook", side_effect=AssertionError("unbounded candidate parser")):
                with self.assertRaisesRegex(ValueError, "cell/column budget"):
                    self.accept(root, workbook, state)
            self.assertNotEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")

    def test_core_rejection_returns_existing_lifecycle_without_b2_policy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture, state, _, workbook, primary = self.project(root)
            row = state["subproblems"]["Q1"]["analysis_evidence_dispositions"][0]
            row.update(disposition="reject", impact_scope="core_answer", return_stage="solve_validate")
            fixture.write_state(root, state)
            baseline = primary.read_bytes()
            self.assertTrue(any("否决了核心答案" in issue for issue in self.accept(root, workbook, state)))
            entry = state["subproblems"]["Q1"]
            self.assertEqual(entry["analysis_execution_status"], "redo_required")
            self.assertIn("solution_workbook", entry["stale_layers"])
            self.assertEqual(state["project"]["current_phase"], "solve_validate")
            self.assertEqual(primary.read_bytes(), baseline)
            row["status"] = "resolved"
            self.assertTrue(runtime._current_structured_rejections(state, ["Q1"])["Q1"]["blocks_primary"])

    def test_mixed_comparison_and_ordinary_pressure_evidence_are_checked_separately(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture, state, _, workbook, primary = self.project(root, ordinary_methods=["参数敏感性", "场景压力测试"])
            entry = state["subproblems"]["Q1"]
            primary_bytes = primary.read_bytes()

            complete = workbook.read_bytes()
            book = openpyxl.load_workbook(workbook)
            del book["场景压力测试"]
            book.save(workbook)
            book.close()
            incomplete = fixture.read_state(root)
            issues = self.accept(root, workbook, incomplete)
            self.assertTrue(any("场景压力测试" in issue for issue in issues), issues)
            self.assertEqual(incomplete, state)
            self.assertEqual(incomplete["subproblems"]["Q1"]["primary_execution_status"], "accepted")

            workbook.write_bytes(complete)
            self.assertEqual(self.accept(root, workbook, state), [])
            self.assertEqual(entry["analysis_execution_status"], "accepted")
            self.assertEqual(entry["primary_execution_status"], "accepted")
            self.assertEqual(primary.read_bytes(), primary_bytes)

    def test_comparison_modify_does_not_suppress_noncomparison_instability(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture, state, _, workbook, _ = self.project(root, ordinary_methods=["参数敏感性"])
            state["subproblems"]["Q1"]["analysis_evidence_dispositions"][0].update(
                disposition="modify", impact_scope="auxiliary_wording")
            fixture.write_state(root, state)
            book = openpyxl.load_workbook(workbook)
            book["结论稳定性汇总"].append(["comparison scoped finding", "多模型检验", "fixture", False])
            book.save(workbook)
            self.assertEqual(self.accept(root, workbook, state), [])
            self.assertEqual(state["subproblems"]["Q1"]["analysis_execution_status"], "accepted")
            self.assertTrue(gate.inspect_gate(root, state, "Q1", boundary="current")["issues"])
            state["subproblems"]["Q1"]["analysis_evidence_dispositions"][0]["status"] = "resolved"
            fixture.write_state(root, state)
            self.assertEqual(gate.inspect_gate(root, state, "Q1", boundary="current")["issues"], [])
            official = root / state["subproblems"]["Q1"]["result_analysis_workbook"]
            accepted_bytes = official.read_bytes()
            book = openpyxl.load_workbook(workbook)
            book["结论稳定性汇总"]["D4"] = False
            book["结论稳定性汇总"]["G4"] = "reject"
            book.save(workbook)
            self.assertTrue(self.accept(root, workbook, state))
            self.assertEqual(state["subproblems"]["Q1"]["result_analysis_status"], "redo_required")
            self.assertEqual(state["project"]["current_phase"], "solve_validate")
            self.assertEqual(official.read_bytes(), accepted_bytes)

    def test_action_closure_only_stales_exact_fragments_and_dependents(self):
        state = {"paper_framework": {"sync_status": "current", "paper_fragments": [
            {"id": "paper.q1", "status": "current", "depends_on": ["claim:case_change"], "anchor": "answer"},
            {"id": "paper.abstract", "status": "current", "depends_on": ["paper.q1"], "anchor": "abstract"},
            {"id": "paper.q2", "status": "current", "depends_on": [], "anchor": "other"}]},
                 "subproblems": {"Q1": {"status": "analyzed", "primary_execution_status": "accepted",
                    "result_quality_status": "passed", "result_summary_status": "current", "artifacts_stale": False,
                    "stale_layers": [], "analysis_comparison": {"checks": [{"disposition_ref": "E1"}]},
                    "analysis_evidence_dispositions": [{"id": "E1", "status": "current", "disposition": "modify",
                                                       "target_claim": "case_change", "impact_scope": "auxiliary_wording"}]}}}
        entry_before = deepcopy(state["subproblems"]["Q1"])
        closure = gate.action_fragment_closure(state, state["subproblems"]["Q1"])
        self.assertEqual(closure["fragment_ids"], ["paper.abstract", "paper.q1"])
        transitions.mark_claim_fragments_stale(state, "Q1", closure["fragment_ids"])
        self.assertEqual([row["status"] for row in state["paper_framework"]["paper_fragments"]], ["stale", "stale", "current"])
        self.assertEqual(state["subproblems"]["Q1"], entry_before)
        self.assertEqual(state["paper_framework"]["sync_status"], "current")
        entry = state["subproblems"]["Q1"]
        entry["analysis_evidence_dispositions"][0].update(target_claim="unbound_claim", paper_or_figure_anchor="unknown")
        self.assertEqual(gate.action_fragment_closure(state, entry)["unbound_ids"], ["E1"])

    def test_changed_plan_only_invalidates_analysis_and_downstream(self):
        entry = {"status": "analyzed", "primary_execution_status": "accepted", "result_quality_status": "passed",
                 "analysis_execution_status": "accepted", "result_analysis_status": "passed",
                 "result_analysis_code": "analysis.py", "stale_layers": []}
        state = {"project": {"current_phase": "result_analysis"}, "subproblems": {"Q1": deepcopy(entry)}}
        snapshot = {"artifact_hashes": {}, "analysis_comparison_observed": {"plan_issues": ["changed digest"]}}
        events = sync._snapshot_transition_events(entry, snapshot)
        self.assertIn("analysis_comparison_plan_changed", events)
        transitions.apply_transition(state, event="analysis_comparison_plan_changed", source_question="Q1", contract=CONTRACT)
        changed = state["subproblems"]["Q1"]
        self.assertEqual(changed["primary_execution_status"], "accepted")
        self.assertEqual(changed["result_quality_status"], "passed")
        self.assertNotIn("solution_workbook", changed["stale_layers"])
        self.assertIn("result_analysis_workbook", changed["stale_layers"])


if __name__ == "__main__":
    unittest.main()
