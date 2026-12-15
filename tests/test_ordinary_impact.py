"""Synthetic, source-bound analysis receipts: a transition is not a failed computation."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import openpyxl
import yaml

from tests import test_user_execution_contract as fixture
from tests import current_receipt_fixture as current
from tests import current_receipt_smoke as smoke
from tests import test_analysis_comparison as comparison
from tests import test_current_receipt as preprocessing
import validate_project_state
from templates.code.starter.comparison_numerics import fit_polynomial
from execution_provenance import current_workbook_receipt_issues


class OrdinaryImpactTests(unittest.TestCase):
    def candidate(self, root, scope, disposition, *, optional=False):
        case = fixture.UserExecutionContractTests()
        case.accept_primary(root, case.make_project(root))
        case.activate_analysis(root)
        experiment, = case.ordinary_experiments(["参数敏感性"])
        experiment.update(impact_scope=scope, criterion="成本最低的方案仍为A", evaluation_scope="需求系数1.0至1.1",
                          requirement_ref="Q1-REQ-01", expected_rows=2)
        plans = [experiment]
        if optional:
            plans.append(dict(experiment, id="extra", required=False))
        code = case.make_analysis_code(root, experiments=plans)
        issues, config = fixture.CODE.validate_script(root, code, "analysis")
        self.assertEqual(issues, [])
        fixture.CODE.update_state(root, config, code)
        candidate = case.make_analysis_workbook(root, code)
        state = case.read_state(root)
        entry = state["subproblems"]["Q1"]
        state["project"]["current_phase"] = "result_analysis"
        state["paper_framework"]["paper_fragments"] = [
            {"id": "paper.q1", "status": "current", "depends_on": [], "anchor": "answer"},
            {"id": "paper.abstract", "status": "current", "depends_on": ["paper.q1"], "anchor": "abstract"},
            {"id": "paper.q2", "status": "current", "depends_on": [], "anchor": "other"}]
        book = openpyxl.load_workbook(candidate)
        design, summary, detail = (book[name] for name in ("分析设计", "结论稳定性汇总", "参数敏感性"))
        design["G1"], design["H1"] = "适用范围", "必答项"
        summary["H1"], summary["I1"] = "影响范围", "证据处置ID"
        for i, row in enumerate(plans, 2):
            design[f"E{i}"] = row["criterion"]
            design[f"G{i}"], design[f"H{i}"] = row["evaluation_scope"], row["requirement_ref"]
            summary[f"H{i}"] = scope
            detail.append(["p", 1.0, 1.0, 1.0, row["id"], "completed"])
        i = len(plans) + 1
        summary[f"D{i}"], summary[f"F{i}"] = False, disposition
        summary[f"C{i}"] = "1.0时方案A，1.1时方案B"
        if scope == "auxiliary_wording":
            summary[f"I{i}"] = "E1"
            entry["analysis_evidence_dispositions"] = [{
                "id": "E1", "status": "current", "disposition": disposition, "impact_scope": scope,
                "method_or_source": plans[-1]["id"], "target_claim": experiment["claim"],
                "key_finding": "需求系数1.1时方案B成本更低", "required_action": "报告切换区间并更正摘要",
                "paper_or_figure_anchor": "answer"}]
        book.save(candidate)
        book.close()
        return case, state, candidate

    def test_real_sweep_can_reject_an_auxiliary_change_without_altering_candidate_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            smoke.prepare(root, "python")
            primary = current.run_python_stage(root, root / "问题一求解/问题一求解.py", {"model": "model.json"})
            self.assertEqual(current.promote_stage(root, primary)[0], [])
            state = current.load_state(root)
            state["subproblems"]["Q1"].update(analysis_methods=["参数敏感性"],
                                              result_analysis_requirement_reason="检验正值及系数扰动效应")
            current.save_state(root, state)
            template = fixture.ROOT / "templates/code/current/q1_analysis.py"
            experiments = fixture.CODE.STAGE_CODE.parse_stage_config(template)[1]["ordinary_experiments"]
            experiments[1]["impact_scope"] = "auxiliary_wording"
            code, _, _ = current.instantiate_stage(root, template, "问题一求解/问题一结果深化分析.py",
                updates={"tolerance": 2, "primary_workbook_sha256": current.file_hash(primary),
                         "ordinary_experiments": experiments})
            current.deliver_stage(root, code)
            candidate = current.run_python_stage(root, code, {"model": "model.json"})
            state = current.load_state(root)
            state["subproblems"]["Q1"]["analysis_evidence_dispositions"] = [{
                "id": "E2", "method_or_source": experiments[1]["id"], "target_claim": experiments[1]["claim"],
                "impact_scope": "auxiliary_wording", "disposition": "reject", "key_finding": "最大偏差1小于阈值2",
                "required_action": "撤回超过阈值的表述", "status": "current"}]
            current.save_state(root, state)
            issues, published, state = current.promote_stage(root, candidate)
            self.assertEqual(issues, [])
            self.assertEqual(candidate.read_bytes(), published.read_bytes())
            self.assertEqual(state["subproblems"]["Q1"]["result_analysis_status"], "passed")

    def test_switch_and_disproved_advantage_keep_main_answer_but_require_revised_paper(self):
        for disposition, optional in (("modify", False), ("reject", True)):
            with self.subTest(disposition=disposition), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                case, state, candidate = self.candidate(root, "auxiliary_wording", disposition, optional=optional)
                entry = state["subproblems"]["Q1"]
                primary = (root / entry["solution_workbook"]).read_bytes()
                self.assertEqual(case.accept_workbook(root, candidate, state), [])
                self.assertEqual(entry["result_analysis_status"], "passed")
                self.assertEqual(entry["primary_execution_status"], "accepted")
                self.assertEqual((root / entry["solution_workbook"]).read_bytes(), primary)
                self.assertEqual([f["status"] for f in state["paper_framework"]["paper_fragments"]],
                                 ["stale", "stale", "current"])
                path = entry["result_analysis_workbook"]
                self.assertTrue(current_workbook_receipt_issues(root, state, path, "analysis", analysis_entry=entry))
                action = entry["analysis_evidence_dispositions"][0]
                action["status"] = "resolved"
                self.assertTrue(current_workbook_receipt_issues(root, state, path, "analysis", analysis_entry=entry))
                for fragment in state["paper_framework"]["paper_fragments"]:
                    fragment["status"] = "current"
                self.assertEqual(current_workbook_receipt_issues(root, state, path, "analysis", analysis_entry=entry), [])
                action["paper_or_figure_anchor"] = "wrong"
                self.assertTrue(current_workbook_receipt_issues(root, state, path, "analysis", analysis_entry=entry))
                entry["analysis_evidence_dispositions"].clear()
                self.assertTrue(current_workbook_receipt_issues(root, state, path, "analysis", analysis_entry=entry))

    def test_unbound_action_cannot_skip_existing_question_text_but_no_manuscript_is_valid(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            case, state, candidate = self.candidate(root, "auxiliary_wording", "modify")
            action = state["subproblems"]["Q1"]["analysis_evidence_dispositions"][0]
            action["paper_or_figure_anchor"] = "wrong"
            fragments = state["paper_framework"]["paper_fragments"]
            fragments[0]["scope"] = "Q1"
            fragments[2].update(scope="Q2", anchor="wrong")
            issues = case.accept_workbook(root, candidate, state)
            self.assertTrue(any("唯一图文锚点" in issue for issue in issues), issues)
            self.assertFalse((root / "问题一求解" / candidate.name).exists())
            state["paper_framework"].pop("paper_fragments")
            self.assertEqual(case.accept_workbook(root, candidate, state), [])

    def test_new_project_requires_frozen_impacts_at_delivery_and_comparison_planning(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            case = fixture.UserExecutionContractTests()
            case.accept_primary(root, case.make_project(root))
            case.activate_analysis(root)
            code = case.make_analysis_code(root)
            state = case.read_state(root)
            issues, config = fixture.CODE.validate_script(root, code, "analysis")
            self.assertEqual(issues, [])
            state["project"]["comparison_policy"] = "one_per_question"
            case.write_state(root, state)
            issues, _ = fixture.CODE.validate_script(root, code, "analysis")
            self.assertTrue(any("expected_rows" in issue and "impact_scope" in issue for issue in issues), issues)
            # The project-level delivery recheck also applies when a caller kept the old config.
            schema = yaml.safe_load((fixture.ROOT / "core/workbook_schema.yaml").read_bytes())
            self.assertTrue(fixture.RECEIPT.ordinary_experiment_issues(
                config, ["参数敏感性"], schema, state=state, require_current=True))
            entry = comparison.comparison_entry()
            plan_issues = fixture.RECEIPT.COMPARISON.plan_impact_issues
            self.assertEqual(plan_issues({}, entry), [])
            self.assertEqual(len(plan_issues(state, entry)), 2)
            for check in entry["analysis_comparison"]["checks"]:
                check.update(impact_scope="auxiliary_wording", requirement_ref="Q1-REQ-01")
            self.assertEqual(plan_issues(state, entry), [])

    def test_missing_action_changed_threshold_or_incomplete_evidence_cannot_publish_or_rewind(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            case, state, candidate = self.candidate(root, "auxiliary_wording", "modify")
            original = candidate.read_bytes()
            cases = (("分析设计", "E2", "事后改标准"), ("分析设计", "G2", "更小范围"),
                     ("结论稳定性汇总", "H2", "core_answer"), ("结论稳定性汇总", "I2", "E2"),
                     ("参数敏感性", "F2", "technical_failure"), ("参数敏感性", None, None),
                     (None, None, None))
            for sheet, cell, value in cases:
                with self.subTest(sheet=sheet, cell=cell):
                    candidate.write_bytes(original)
                    copy = deepcopy(state)
                    if sheet:
                        book = openpyxl.load_workbook(candidate)
                        if cell:
                            book[sheet][cell] = value
                        else:
                            book[sheet].delete_rows(3)
                        book.save(candidate)
                        book.close()
                    else:
                        copy["subproblems"]["Q1"]["analysis_evidence_dispositions"].clear()
                    self.assertTrue(case.accept_workbook(root, candidate, copy))
                    self.assertEqual(copy["project"]["current_phase"], "result_analysis")
                    self.assertEqual(copy["subproblems"]["Q1"]["primary_execution_status"], "accepted")
                    self.assertFalse((root / "问题一求解" / candidate.name).exists())

    def test_core_or_model_counterexample_routes_to_its_own_gate_even_when_exploratory(self):
        for scope, phase in (("core_answer", "solve_validate"), ("model_validity", "model_design")):
            with self.subTest(scope=scope), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                case, state, candidate = self.candidate(root, scope, "reject", optional=True)
                self.assertIn("存在核心结论未保持", case.accept_workbook(root, candidate, state))
                self.assertEqual(state["project"]["current_phase"], phase)
                self.assertEqual(state["next_gate"]["module"], phase)
                self.assertEqual(state["subproblems"]["Q1"]["result_analysis_status"], "redo_required")
                self.assertFalse((root / "问题一求解" / candidate.name).exists())

    def test_shared_data_failure_precedes_recalculation(self):
        state = {"project": {"current_phase": "result_analysis"}, "preprocessing": {
            "decision": "project_level", "status": "accepted", "quality_status": "passed"},
            "subproblems": {"Q1": {"status": "solved", "primary_execution_status": "accepted",
                                     "analysis_execution_status": "accepted"}}}
        contract = yaml.safe_load((fixture.ROOT / "core/state_transition_contract.yaml").read_bytes())
        fixture.RECEIPT._apply_analysis_events(state, "Q1", {"analysis_preprocessing_rejected"}, contract)
        self.assertEqual(state["project"]["current_phase"], "data_preprocessing")
        self.assertEqual(state["preprocessing"]["status"], "stale")
        self.assertEqual(state["subproblems"]["Q1"]["result_analysis_status"], "redo_required")

    def test_shared_data_repair_allows_waiting_for_corrected_run_only_with_pending_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fixture.UserExecutionContractTests().make_project(root)
            (root / "data.csv").write_text("id,mass_g\nP1,1250\nP2,3000\n", encoding="utf-8")
            candidate = preprocessing.run_preprocessing(root, source_relative="data.csv")
            self.assertEqual(fixture.RECEIPT.promote_candidate(root, candidate, write=True), [])
            state = current.load_state(root)
            state["project"]["current_phase"] = "result_analysis"
            contract = yaml.safe_load((fixture.ROOT / "core/state_transition_contract.yaml").read_bytes())
            fixture.RECEIPT._apply_analysis_events(state, "Q1", {"analysis_preprocessing_rejected"}, contract)
            current.save_state(root, state)
            code = root / state["preprocessing"]["code"]
            code.write_bytes(code.read_bytes() + b"\n# corrected conversion\n")
            current.deliver_stage(root, code)
            state = current.load_state(root)
            self.assertEqual(state["preprocessing"]["status"], "awaiting_user_preprocessing")
            self.assertEqual(state["subproblems"]["Q1"]["result_analysis_status"], "redo_required")

            def restart_issues():
                return [issue for issue in validate_project_state.validate_state_payload(state, project_root=root)
                        if "redo_required must return" in issue]

            self.assertEqual(restart_issues(), [])
            self.assertEqual(state["preprocessing"]["workbook_sha256"], current.file_hash(
                root / state["preprocessing"]["workbook"]))
            corrected = current.run_python_stage(root, code, {"samples": root / "data.csv"})
            self.assertEqual(fixture.RECEIPT.promote_candidate(root, corrected, write=True), [])
            repaired = current.load_state(root)
            self.assertEqual(repaired["project"]["current_phase"], "solve_validate")
            self.assertEqual(repaired["preprocessing"]["workbook_sha256"], current.file_hash(corrected))
            state["preprocessing"]["quality_status"] = "passed"
            self.assertTrue(restart_issues())
            state["preprocessing"].update(quality_status="pending", status="accepted")
            self.assertTrue(restart_issues())

    def test_one_claim_cannot_acquire_a_second_impact_or_omit_a_frozen_field(self):
        schema = yaml.safe_load((fixture.ROOT / "core/workbook_schema.yaml").read_bytes())
        plan, = fixture.UserExecutionContractTests.ordinary_experiments(["参数敏感性"])
        plan.update(impact_scope="core_answer", criterion="同一最优方案", evaluation_scope="给定需求范围",
                    requirement_ref="Q1-REQ-01", expected_rows=2)
        verify = fixture.RECEIPT.WORKBOOK_VALIDATION.ordinary_experiment_plan_issues
        self.assertEqual(verify([plan], schema=schema), [])
        self.assertTrue(verify([plan, dict(plan, id="extra", required=False, impact_scope="auxiliary_wording")],
                               schema=schema))
        for key in ("impact_scope", "criterion", "evaluation_scope", "requirement_ref", "expected_rows"):
            with self.subTest(key=key):
                self.assertTrue(verify([{k: v for k, v in plan.items() if k != key}], schema=schema))

    def test_pointwise_temperature_comparison_can_reverse_on_independent_holdouts(self):
        # Freeze the same structural comparison before either synthetic holdout is evaluated.
        scope = comparison.comparison_scope()
        scope["questions"] = scope["questions"][:1]
        scope["questions"][0].update(question="二次模型在第5至7分钟是否更准？", target_claim="二次模型留出MAE更低")
        scope["questions"][0]["evaluation"].update(direction="lower", metric="MAE", unit="℃")
        entry = comparison.comparison_entry(scope)
        entry["analysis_methods"] = ["多模型检验"]
        check, = entry["analysis_comparison"]["checks"]
        check.update(impact_scope="auxiliary_wording", requirement_ref="Q1-REQ-01")
        check["criterion"].update(relation="ge", threshold="0.000001", unit="℃", arithmetic_tolerance="1e-10")
        check["evidence_refs"][0]["baseline"]["selector"]["row_key"]["指标"] = "MAE"
        frozen = comparison.COMPARISON.inspect_plan(entry, question="Q1", specs=scope)
        self.assertEqual(frozen["issues"], [])
        rules = yaml.safe_load((fixture.ROOT / "core/claim_evidence_contract.yaml").read_bytes())
        train = [20, 22.5, 26, 30.5, 36]
        predictions = [fit_polynomial(range(5), train, degree, "QR", range(5, 8))[1] for degree in (2, 1)]
        for holdout, expected in (([42, 48, 52], (3, 13 / 3)), ([42, 48, 49], (4, 10 / 3))):
            with self.subTest(holdout=holdout):
                errors = [[abs(y - p) for y, p in zip(holdout, pred)] for pred in predictions]
                mae = [sum(values) / len(values) for values in errors]
                self.assertAlmostEqual(mae[0], expected[0])
                self.assertAlmostEqual(mae[1], expected[1])
                if mae[0] < mae[1]:
                    self.assertAlmostEqual(errors[0][-1] - errors[1][-1], 1.5)

                baseline, alternate = mae
                difference = alternate - baseline
                primary = comparison.workbook_bytes({"核心指标": [["指标", "实例或场景", "单位", "数值"],
                                                                ["MAE", "holdout", "℃", baseline]]})

                def pointwise(sheets):
                    del sheets["同模型多算法检验"]
                    row = sheets["多模型检验"][1]
                    row[6:10] = ["MAE", "℃", baseline, alternate]
                    row[11], row[13] = difference, difference >= 1e-6
                    sheets["留出逐点误差"] = [["时刻", "实测", "二次预测", "线性预测", "二次绝对误差", "线性绝对误差"],
                                              *zip(range(5, 8), holdout, *predictions, *errors)]

                _, analysis = comparison.captured_books(mutation=pointwise)
                action = dict(entry["analysis_evidence_dispositions"][0], target_claim=check["target_claim"],
                              key_finding=f"线性与二次模型的MAE之差为{difference:.2f}℃")
                if difference < 0:
                    action.update(disposition="reject", impact_scope="auxiliary_wording", required_action="撤回二次优势")

                def inspect(plan, action):
                    return comparison.COMPARISON.inspect_evidence(
                        plan, primary_bytes=primary, analysis_bytes=analysis, dispositions=[action], comparison_rules=rules)

                report = inspect(frozen["plan"], action)
                self.assertEqual(report["issues"], [])
                self.assertEqual(report["covered_ids"], ["CMP-Q1-01"])
                if difference < 0:
                    self.assertTrue(inspect(frozen["plan"], dict(action, disposition="support"))["issues"])
                    # A best-model requirement makes the same loss invalidate the selected answer.
                    check["impact_scope"] = "core_answer"
                    mandatory = comparison.COMPARISON.inspect_plan(entry, question="Q1", specs=scope)
                    self.assertNotEqual(mandatory["plan_sha256"], frozen["plan_sha256"])
                    self.assertTrue(inspect(mandatory["plan"], action)["issues"])
                    action.update(impact_scope="core_answer", return_stage="solve_validate", required_action="重查选型")
                    report = inspect(mandatory["plan"], action)
                    self.assertEqual(report["issues"], [])
                    self.assertEqual(report["disposition_impacts"][0]["event"], "core_answer_rejected")
