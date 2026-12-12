"""Consume real routed sources across boundaries without advancing a project.

Accepted project fixtures run the small binary model through current delivery
and receipt checks. The reader itself must return sources without writing to
that project or changing the resolved qualification.
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import read_stage
from reading_plan import validate_chunk_coverage
from reading_plan_cases import build_project
from resolve_runtime import resolve_runtime


def project_bytes(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in root.rglob("*") if path.is_file()}


class StageReadingLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The source checkout is the actual CI commit. No current-file snapshot
        # is mocked as a Git blob, and no entire repository fixture is copied.
        cls.commit = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()

    def consume(self, plan, path, *, surface="read_now", stage_id=None,
                condition=None, chunk_lines=4096):
        before = deepcopy(plan)
        original = (ROOT / path).read_bytes()
        options = {"stage_id": stage_id, "condition": condition,
                   "chunk_lines": chunk_lines}
        first = read_stage.extract(
            plan, ROOT, self.commit, surface, path, **options)
        outputs = [first] + [
            read_stage.extract(plan, ROOT, self.commit, surface, path,
                               chunk_index=index, **options)
            for index in range(1, first["chunk_count"])
        ]
        chunks = [output["returned_chunk"] for output in outputs]
        coverage = validate_chunk_coverage(first["required_ranges"], chunks, expected_source=original)
        self.assertTrue(coverage["complete"], coverage)
        lines = original.decode("utf-8").splitlines(keepends=True)
        expected = "".join("".join(lines[start - 1:end])
                           for start, end in first["required_ranges"])
        text = "".join(chunk["text"] for chunk in chunks)
        self.assertEqual(text, expected)
        self.assertTrue(text.strip())
        for output in outputs:
            self.assertEqual(output["status"], "source_text_returned_not_stage_or_gate_passed")
            self.assertEqual(output["gate_status"], "not_executed_by_reader")
            self.assertEqual(output["source_identity"]["selected_commit"], self.commit)
            self.assertEqual(output["source_identity"]["sha256"],
                             hashlib.sha256(original).hexdigest())
        # This protects every current plan field, including future additive
        # assurance fields, instead of maintaining another list of gate names.
        self.assertEqual(plan, before)
        self.assertEqual((ROOT / path).read_bytes(), original)
        return text, outputs

    def test_real_routes_return_body_without_advancing_the_resolved_plan(self):
        cases = (
            ("problem_analysis", {}, "modules/01_problem_audit.md", None),
            ("new_problem_design", {"objective": "optimization"},
             "modules/02_model_design.md", "awaiting_model_approval"),
            ("code_and_solution", {
                "objective": "optimization", "solver_backend": "python",
                "preprocessing_decision": "not_needed",
                "available_artifacts": ["locked_model_spec"],
            }, "modules/03_solve_validate.md", "awaiting_user_execution"),
            ("result_analysis", {
                "objective": "prediction", "solver_backend": "python",
                "available_artifacts": ["accepted_solution_workbook", "result_quality_report"],
            }, "modules/03_result_analysis.md", "awaiting_user_execution"),
            ("returned_workbook_validation", {}, "core/user_execution_contract.yaml", None),
            ("editable_mechanism_diagram", {"request": "绘制可编辑机理图。"},
             "modules/04_figure_evidence.md", None),
            ("latex", {"competition": "MCM"},
             "modules/05_writing/paper_writing_protocol.md", None),
            ("full_submission", {"competition": "CUMCM"},
             "modules/06_review/final_delivery.md", None),
        )
        for intent, arguments, path, pause in cases:
            with self.subTest(intent=intent):
                plan = resolve_runtime(intent, **arguments)
                self.assertEqual(plan["pause_state"], pause)
                self.assertFalse(plan["task_code_execution_allowed"])
                self.consume(plan, path)
                if intent == "code_and_solution":
                    declaration = next(row for row in plan["assurance"]["artifact_assurance"]["evidence"]
                                       if row["artifact"] == "locked_model_spec")
                    self.assertEqual(declaration["status"], "declared_unverified")
                    self.assertNotIn("accepted_solution_workbook",
                                     plan["assurance"]["artifact_assurance"]["effective_artifacts"])
                elif intent == "returned_workbook_validation":
                    self.assertEqual(plan["assurance"]["artifact_assurance"]["effective_artifacts"], [])
                elif intent == "latex":
                    self.assertEqual(plan["reading_plan"]["profile"], "full")
                    self.assertNotEqual((plan.get("writing_runtime") or {}).get("mode"), "compact")
                    self.assertIn("core/writing_reasoning_contract.yaml", plan["load_order"])

    def test_web_and_runtime_use_the_same_startup_profiles(self):
        instructions = (ROOT / "PROJECT_INSTRUCTIONS.md").read_text(encoding="utf-8")
        copied = instructions.split('<a id="web-app-start"></a>', 1)[1].split("```text\n", 1)[1].split("\n```", 1)[0]
        startup = yaml.safe_load((ROOT / "core/bootstrap.yaml").read_bytes())["startup_contract"]
        for path in ("core/bootstrap.yaml", startup["volume_index"]):
            self.assertIn(path, copied)
        expected = {
            "current_action_text": ("field_explanation", "visual_only_edit", "maintenance"),
            "public_business_volumes": ("new_contest", "formal_single_question", "promote_to_formal"),
            "public_business_volumes_and_current_framework": ("cross_chat_formal_resume", "formal_context_lost"),
        }
        for reading, events in expected.items():
            for event in events:
                with self.subTest(event=event):
                    self.assertEqual(startup["profiles"][startup["events"][event]]["reading"], reading)

    def test_new_contest_and_formal_question_open_without_a_selector(self):
        opening = resolve_runtime(request="这是一道新赛题，请审题并建模。")
        self.assertEqual(opening["startup_reading"]["event"], "new_contest")
        plan = resolve_runtime("new_problem_design", objective="optimization", question="Q1",
                               request="为第一问建立正式模型。")
        self.assertEqual(plan["startup_reading"]["event"], "formal_single_question")
        self.assertEqual(plan["startup_reading"]["source_commit"], self.commit)
        self.assertEqual(plan["startup_reading"]["volume_index"], "core/full_reading/README.md")
        self.assertEqual(plan["pause_state"], "awaiting_model_approval")
        self.assertFalse(plan["task_code_execution_allowed"])
        _, returned = self.consume(plan, "modules/02_model_design.md")
        self.assertEqual(returned[0]["gate_status"], "not_executed_by_reader")

    def test_initial_materials_and_mixed_requests_preserve_formal_intake(self):
        cases = (("这是新赛题，请审题。", "new_contest"),
                 ("只问第一问，请审题并建立模型。", "formal_single_question"),
                 ("解释一下字段后再正式建模。", "promote_to_formal"))
        for request, event in cases:
            with self.subTest(request=request):
                plan = resolve_runtime(request=request, available_artifacts=["problem_statement", "raw_data"])
                self.assertEqual(plan["startup_reading"]["event"], event)
                self.assertIn("modules/01_problem_audit.md", plan["modules"])
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "state").mkdir()
            (project / "state/project_state.yaml").write_text("subproblems: {Q1: {}}\n", encoding="utf-8")
            plan = resolve_runtime(request="这是新赛题，请审题。", project_root=project)
            self.assertEqual(plan["startup_reading"]["event"], "new_contest")
        change = resolve_runtime("figures", request="只改配色，同时对数据平滑。")
        self.assertNotIn("startup_reading", change)

    def test_term_consultation_preserves_independent_workflow_actions(self):
        cases = (
            ("请解释字段含义，然后给出建模方案。", "给出建模方案。", "new_problem_design"),
            ("请解释字段含义，然后生成第一问的主求解代码。", "生成第一问的主求解代码。", "code_and_solution"),
            ("解释一下字段，再绘制结果图。", "绘制结果图。", "figures"),
            ("解释一下字段，接着撰写 LaTeX 论文草稿。", "撰写 LaTeX 论文草稿。", "latex"),
            ("建模方案是什么意思？再绘制结果图。", "绘制结果图。", "figures"),
            ("绘制结果图，然后解释一下字段。", "绘制结果图。", "figures"),
        )
        for request, action, intent in cases:
            with self.subTest(request=request):
                direct = resolve_runtime(request=action)
                mixed = resolve_runtime(request=request)
                self.assertEqual(mixed["intents"], [intent])
                self.assertEqual(mixed.get("startup_reading"), direct.get("startup_reading"))
                self.assertEqual(mixed["pre_delivery_gates"], direct["pre_delivery_gates"])
                self.assertEqual(mixed["pause_state"], direct["pause_state"])
        actions = "绘制结果图，同时撰写 LaTeX 论文草稿。"
        direct = resolve_runtime(request=actions)
        mixed = resolve_runtime(request="先解释字段，然后" + actions)
        self.assertEqual(set(mixed["intents"]), {"figures", "latex"})
        self.assertEqual(mixed["pre_delivery_gates"], direct["pre_delivery_gates"])
        for request in ("建模方案是什么意思？", "请解释结果图中的颜色是什么意思？",
                        "建模方案是什么意思？暂不生成求解代码。", "RMSE 是什么意思？谢谢"):
            with self.subTest(request=request):
                scoped = resolve_runtime(request=request)
                self.assertEqual(scoped["startup_reading"]["event"], "field_explanation")
                self.assertEqual(scoped["intents"], [])
                self.assertEqual(scoped["pre_delivery_gates"], [])

    def test_scoped_requests_and_ongoing_question_do_not_restart_intake(self):
        for request, event in (("只解释字段 flow 的含义。", "field_explanation"),
                               ("RMSE 是什么意思？", "field_explanation"),
                               ("只改图例和配色。", "visual_only_edit"),
                               ("只解释“转为正式建模”这个术语。", "field_explanation")):
            with self.subTest(request=request):
                selection = resolve_runtime(request=request)["startup_reading"]
                self.assertEqual((selection["event"], selection["profile"]), (event, "scoped"))
                self.assertNotIn("manifest", selection)
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            build_project(ROOT, project, "current")
            plan = resolve_runtime("new_problem_design", project_root=project, question="Q1")
            self.assertNotIn("startup_reading", plan)
            self.assertFalse(plan["task_code_execution_allowed"])

    def test_recovery_reads_current_framework_and_requires_missing_evidence(self):
        text = "跨会话恢复正式任务。"
        missing = resolve_runtime(request=text)
        self.assertEqual(missing["startup_reading"]["profile"], "recovery")
        self.assertEqual(missing["reading_plan"]["status"], "evidence_required")
        self.assertEqual(missing["reading_plan"]["framework_read"]["scope"], "full")
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            build_project(ROOT, project, "current")
            plan = resolve_runtime(request=text, project_root=project)
            self.assertEqual(plan["startup_reading"]["event"], "cross_chat_formal_resume")
            framework = plan["reading_plan"]["framework_read"]
            self.assertEqual(framework["scope"], "full")
            self.assertEqual(framework["status"], "planned")

    def test_startup_override_checks_pin_and_preserves_delivery_gates(self):
        arguments = dict(objective="optimization", question="Q1")
        original = resolve_runtime("new_problem_design", **arguments)
        for event, profile in (("formal_single_question", "formal"),
                               ("visual_only_edit", "scoped"), ("formal_context_lost", "recovery")):
            with self.subTest(event=event):
                current = resolve_runtime("new_problem_design", **arguments,
                                          startup_event=event, source_commit=self.commit)
                selection = current["startup_reading"]
                self.assertEqual(current["pre_delivery_gates"], original["pre_delivery_gates"])
                self.assertEqual(current["task_code_execution_allowed"], original["task_code_execution_allowed"])
                self.assertEqual((selection["profile"], selection["source_commit"], selection["status"]),
                                 (profile, self.commit, "selection_only"))
                if profile != "scoped":
                    self.assertEqual(selection["manifest"], "core/full_reading/manifest.json")
                    self.assertEqual(selection["reader"], "scripts/read_stage.py")
        for extra, error in ((dict(candidate_startup_event="new_contest"), "原固定提交"),
                             (dict(startup_event="v11_full_read"), "原固定提交"),
                             (dict(startup_event="unknown"), "unknown startup event"),
                             (dict(startup_event="new_contest", source_commit="0" * 40), "source checkout changed")):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, error):
                resolve_runtime("new_problem_design", **arguments, **extra)

    def test_preprocessing_dispositions_keep_their_original_execution_pause(self):
        for decision in ("not_needed", "question_local", "project_level"):
            with self.subTest(decision=decision):
                plan = resolve_runtime(
                    "full_solution", objective="optimization", solver_backend="python",
                    available_artifacts=["locked_model_spec"],
                    preprocessing_decision=decision,
                )
                if decision == "project_level":
                    self.assertEqual(plan["pause_state"], "awaiting_user_preprocessing")
                    self.assertNotIn("modules/03_solve_validate.md", plan["modules"])
                    path = "modules/03_data_preprocessing.md"
                else:
                    self.assertEqual(plan["pause_state"], "awaiting_user_execution")
                    self.assertNotIn("modules/03_data_preprocessing.md", plan["modules"])
                    path = "modules/03_solve_validate.md"
                body, _ = self.consume(plan, path)
                self.assertEqual(body, (ROOT / path).read_text(encoding="utf-8"))
                row = next(line for line in body.splitlines() if line.startswith(f"| `{decision}` |"))
                expected = {"project_level": "统一工作簿", "not_needed": "原始附件",
                            "question_local": "局部变换"}
                self.assertIn(expected[decision], row)
                self.assertFalse(plan["task_code_execution_allowed"])

    def test_not_required_disposition_needs_reason_and_never_creates_analysis(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            build_project(ROOT, project, "current")
            state_path = project / "state/project_state.yaml"
            state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
            question = state["subproblems"]["Q1"]
            for field in ("result_analysis_code", "result_analysis_workbook"):
                relative = question.pop(field, None)
                if relative and (project / relative).is_file():
                    (project / relative).unlink()
            question.pop("analysis_code_sha256", None)
            question["solver_execution"].pop("analysis", None)
            for field in ("artifact_hashes", "validated_artifact_hashes"):
                for layer in ("analysis_code", "result_analysis_workbook"):
                    question.get(field, {}).pop(layer, None)
            question.update(result_analysis_status="not_required", analysis_execution_status="pending")
            for reason in ("Synthetic primary result needs no independent analysis.", ""):
                with self.subTest(has_reason=bool(reason)):
                    question["result_analysis_requirement_reason"] = reason
                    state_path.write_text(
                        yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
                    before = project_bytes(project)
                    plan = resolve_runtime("full_workflow", project_root=project, question="Q1")
                    disposition = next(
                        row for row in plan["assurance"]["artifact_assurance"]["evidence"]
                        if row["artifact"] == "result_analysis_not_required")
                    self.assertEqual(disposition["status"], "verified" if reason else "not_accepted")
                    if reason:
                        self.assertNotIn("modules/03_result_analysis.md", plan["modules"])
                        self.assertNotIn("result_analysis_code", plan["module_terminal_outputs"])
                    self.consume(plan, "core/user_execution_contract.yaml")
                    self.assertEqual(project_bytes(project), before)

    def test_question_and_chapter_boundaries_return_text_again_at_same_commit(self):
        texts = []
        for question in ("Q1", "Q2"):
            plan = resolve_runtime("latex", competition="CUMCM", question=question)
            self.assertEqual(plan["assurance"]["context"]["question"], question)
            self.assertFalse(plan["assurance"]["context"]["project_state_loaded"])
            text, _ = self.consume(
                plan, "modules/05_writing/paper_writing_protocol.md",
                surface="writing_stage", stage_id="question_model_solution_result_validation")
            texts.append(text)
        self.assertEqual(texts[0], texts[1])

        # This starts from a deliberately lossy summary, not from an assertion
        # that a platform compression event has occurred or been detected.
        summary = {"next_stage": "problem_analysis", "question": "Q2"}
        recovered = resolve_runtime("latex", competition="CUMCM", question=summary["question"])
        recovered_text, _ = self.consume(
            recovered, "modules/05_writing/paper_writing_protocol.md",
            surface="writing_stage", stage_id=summary["next_stage"])
        restatement, _ = self.consume(
            recovered, "modules/05_writing/paper_writing_protocol.md",
            surface="writing_stage", stage_id="problem_restatement")
        self.assertNotEqual(recovered_text, restatement)
        # An unscoped source read restores rules, not current project facts.
        self.assertFalse(recovered["assurance"]["context"]["project_state_loaded"])

    def test_question_reading_uses_current_model_and_measures_all_selected_bytes(self):
        stage = "question_model_solution_result_validation"
        protocol = "modules/05_writing/paper_writing_protocol.md"
        manifest = "templates/latex/cumcm/hsk/template_manifest.yaml"
        plan = resolve_runtime("latex", competition="CUMCM", question="Q1")
        common = {"确认本轮写作输入", "按当前模板安排章节", "连接段落与各问", "从条件推出关键公式", "说明化简和核心模型",
                  "说明算法和求解前提", "给出结果并检验结论", "让图表参与论证", "统一术语并规范引用和行文"}
        selected = {
            None: None,
            "optimization_model": "用变量表达优化目标与约束",
            "nonoptimization_model": "非优化模型的作用关系",
            "adaptive_core_model_summary": None,
        }
        # B04's actual ordinary question read was 51,884 bytes, including the figure preflight.
        # Measure the exact returned range union for every Skill source, not whole-file sizes.
        for condition, model_section in selected.items():
            with self.subTest(condition=condition):
                rows, _ = read_stage.select_sources(plan, ROOT, "writing_stage", stage_id=stage, condition=condition)
                expected_files = {protocol, manifest} if condition == "adaptive_core_model_summary" else {protocol}
                preflight = "core/writing_runtime_contract.yaml"
                self.assertEqual({row["path"] for row in rows}, expected_files | {preflight})
                returned = {}
                for row in rows:
                    self.assertEqual(row["resolution"], "exact")
                    body, _ = self.consume(plan, row["path"], surface="writing_stage", stage_id=stage,
                                           condition=condition)
                    self.assertEqual(len(body.encode("utf-8")), row["planned_bytes"])
                    returned[row["path"]] = body
                capability = "per_question_writing_capability_preflight"
                self.assertEqual(yaml.safe_load(returned[preflight])[capability],
                                 yaml.safe_load((ROOT / preflight).read_bytes())[capability])
                source = next(row for row in rows if row["path"] == protocol)
                headings = {title.split(" ", 1)[1] for title in source["selectors"]["headings"]}
                self.assertEqual(headings, common | ({model_section} if model_section else set()))
                for excluded in ("### 问题重述", "### 核对装配后的章节交接", "## 撰写固定格式摘要"):
                    self.assertNotIn(excluded + "\n", returned[protocol])
                for candidate in ("用变量表达优化目标与约束", "非优化模型的作用关系"):
                    self.assertEqual("### " + candidate + "\n" in returned[protocol], candidate == model_section)
                if manifest in returned:
                    rendering = yaml.safe_load(returned[manifest])["core_model_summary_rendering"]
                    complete = yaml.safe_load((ROOT / manifest).read_bytes())["core_model_summary_rendering"]
                    self.assertEqual(rendering, {"semantic_to_rendering_mode": complete["semantic_to_rendering_mode"]})
                old_sources = sum(len(returned[path].encode("utf-8")) for path in expected_files)
                self.assertLess(old_sources, 51884 // 2)

    def test_unknown_capabilities_require_explicit_body_selection_and_stay_unadjudicated(self):
        plan = resolve_runtime("latex", competition="CUMCM", question="Q1")
        stage = "question_model_solution_result_validation"
        before = deepcopy(plan)
        _, pending = read_stage.select_sources(plan, ROOT, "writing_stage", stage_id=stage)
        self.assertTrue(any(row["status"] == "unresolved_condition" for row in pending))
        for condition, path in (
            ("proposition_or_proof", "packs/artifact/proposition_proof.md"),
            ("stepwise_or_pseudocode", "packs/artifact/algorithm_flow.md"),
        ):
            with self.subTest(condition=condition):
                with self.assertRaisesRegex(ValueError, "not uniquely selected"):
                    read_stage.extract(plan, ROOT, self.commit, "writing_stage", path, stage_id=stage)
                rows, _ = read_stage.select_sources(plan, ROOT, "writing_stage", stage_id=stage, condition=condition)
                reasoning = next(row for row in rows if row["path"] == "core/writing_reasoning_contract.yaml")
                self.assertEqual(reasoning["resolution"], "exact")
                self.assertFalse(reasoning["selectors"])
                self.assertEqual(reasoning["planned_bytes"], reasoning["source_bytes"])
                _, outputs = self.consume(
                    plan, path, surface="writing_stage", stage_id=stage, condition=condition)
                self.assertTrue(any(
                    row["status"] == "requires_current_project_fact_adjudication"
                    for row in outputs[0]["unresolved_inputs_or_conditions"]))
        self.assertEqual(plan, before)

    def test_question_writing_keeps_applicable_sources_and_dispute_expansion(self):
        runtime = "core/writing_runtime_contract.yaml"
        reasoning = "core/writing_reasoning_contract.yaml"
        stage = "question_model_solution_result_validation"
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            build_project(ROOT, project, "current")
            options = dict(competition="CUMCM", project_root=project, question="Q1")
            plan = resolve_runtime("latex", request="请写第一问的模型建立与求解。", **options)
            source, _ = self.consume(plan, runtime)
            initial = yaml.safe_load(source)
            self.assertIn("current_question_evidence_bundle", initial)
            self.assertIn("hard_rules", initial["template_first_progressive_authoring"])
            self.assertNotIn("stages", initial["template_first_progressive_authoring"])
            full, _ = self.consume(plan, reasoning, surface="writing_stage", stage_id=stage,
                                   condition="complex_semantic_dispute")
            self.assertEqual(full.encode("utf-8"), (ROOT / reasoning).read_bytes())
            for request in ("调整摘要措辞", "覆盖模板并撰写第一问", "撰写第二问的模型",
                            "调整第一问和第二问的章节交接"):
                with self.subTest(request=request):
                    other = resolve_runtime("latex", request=request, **options)
                    body, _ = self.consume(other, runtime)
                    self.assertEqual(body.encode("utf-8"), (ROOT / runtime).read_bytes())

            with self.assertRaisesRegex(ValueError, "review-only"):
                resolve_runtime("latex", request="终审全文", **options)
            review = resolve_runtime("review", request="终审全文", **options)
            self.assertEqual(review["reading_plan"]["profile"], "review")

    def test_primary_code_scope_preserves_user_execution_and_refuses_mixed_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            build_project(ROOT, project, "current")
            before = project_bytes(project)
            options = dict(competition="CUMCM", project_root=project, question="Q1")
            plan = resolve_runtime("code_and_solution", request="请按获批模型编写 Q1 的 Python 主求解脚本。", **options)
            self.assertEqual(plan["reading_plan"]["profile"], "approved_python_primary")
            self.assertFalse(plan["task_code_execution_allowed"])
            self.assertEqual(plan["pause_state"], "awaiting_user_execution")
            sources = {row["path"]: row for row in plan["reading_plan"]["read_now"]}
            for path in ("core/project_state.schema.yaml", "core/writing_reasoning_contract.yaml",
                         "modules/01_problem_audit.md", "modules/02_model_design.md"):
                self.assertNotIn(path, sources)
            self.assertIn("模型论文框架.md", sources)
            self.assertIn("state/project_state.yaml", sources)
            for path in ("packs/task/optimization.md", "packs/task/scheduling.md", "core/numerical_verification_contract.yaml"):
                body, _ = self.consume(plan, path)
                self.assertEqual(body.encode("utf-8"), (ROOT / path).read_bytes())
            workbook, _ = self.consume(plan, "core/workbook_schema.yaml")
            schema = yaml.safe_load(workbook)["solution_workbook"]
            self.assertEqual(set(schema["objective_profiles"]), {"optimization"})
            self.assertEqual(set(schema["structure_profiles"]), {"scheduling"})
            complete = yaml.safe_load((ROOT / "core/workbook_schema.yaml").read_bytes())["solution_workbook"]
            for kind in ("common_required_sheets", "common_recommended_sheets"):
                self.assertEqual(schema[kind], complete[kind])
            returned, _ = self.consume(plan, "core/user_execution_contract.yaml")
            contract = yaml.safe_load(returned)
            self.assertEqual(contract["default_mode"]["execution_owner"], "user")
            self.assertIn("execution_scale", contract["code_delivery"])
            self.assertIn("approved_primary_quality", contract["code_delivery"])
            self.assertIn("run_receipt_protocol", contract["code_delivery"])
            self.assertIn("result_handoff", contract)
            self.assertIn("solver_backends", contract)
            self.assertNotIn("auxiliary_inputs", contract["code_delivery"])
            for kwargs in ({"request": "改目标后编写第一问主求解脚本"},
                           {"request": "请提供问题二的 Python 主求解程序"},
                           {"request": "生成主求解代码并运行"},
                           {"request": "生成主求解代码", "solver_backend": "matlab"},
                           {"request": "生成主求解代码", "preprocessing_decision": "question_local"},
                           {"request": "生成主求解代码并编写深化入口"}):
                with self.subTest(kwargs=kwargs):
                    other = resolve_runtime("code_and_solution", **kwargs, **options)
                    self.assertEqual(other["reading_plan"]["profile"], "full")
            self.assertEqual(project_bytes(project), before)

    def test_primary_code_first_delivery_binds_raw_inputs_without_requiring_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            build_project(ROOT, project, "current")
            path = project / "state/project_state.yaml"
            state = yaml.safe_load(path.read_bytes())
            entry = state["subproblems"]["Q1"]
            for key in ("code", "result_analysis_code", "solution_workbook", "result_analysis_workbook"):
                (project / entry.pop(key)).unlink()
            for key in ("solver_execution", "primary_code_sha256", "analysis_code_sha256", "result_quality_status",
                        "result_analysis_status", "data_hash", "validated_data_hash", "artifact_hashes", "validated_artifact_hashes"):
                entry.pop(key)
            entry.update(primary_execution_status="pending", analysis_execution_status="pending")
            self.assertEqual(len(state["data"]["sources"]), 1)
            for source in state["data"]["sources"]:
                source["name"] = "附件1"
                source["sha256"] = hashlib.sha256((project / source["path"]).read_bytes()).hexdigest()
            path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            options = dict(competition="CUMCM", request="交付问题一的 Python 主求解代码。", project_root=project, question="Q1")
            plan = resolve_runtime("code_and_solution", **options)
            self.assertEqual(plan["reading_plan"]["profile"], "approved_python_primary", plan["reading_plan"]["reasons"])
            self.assertEqual(plan["pause_state"], "awaiting_user_execution")
            self.assertFalse(plan["task_code_execution_allowed"])
            raw = project / "data.csv"
            original = raw.read_bytes()
            raw.write_bytes(original + b"9,7\n")
            self.assertEqual(resolve_runtime("code_and_solution", **options)["reading_plan"]["profile"], "full")
            raw.write_bytes(original)
            source = {"name": "附件1", "path": raw.name, "role": "输入", "sha256": hashlib.sha256(original).hexdigest()}
            state["data"] = {"active_source_mode": "raw", "sources": [source]}
            path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            attachment_plan = resolve_runtime("code_and_solution", **options)
            self.assertEqual(attachment_plan["reading_plan"]["profile"], "approved_python_primary")
            state["preprocessing"]["downstream_data_source"] = "preprocessed"
            path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            contradictory = resolve_runtime("code_and_solution", **options)
            self.assertEqual(contradictory["reading_plan"]["profile"], "full")
            del state["preprocessing"]["downstream_data_source"]
            path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            (project / "data.csv").write_text("x,y\n9,7\n", encoding="utf-8")
            changed = resolve_runtime("code_and_solution", **options)
            self.assertEqual(changed["reading_plan"]["profile"], "full")

    def test_code_reading_uses_the_approved_preprocessing_decision(self):
        from semantic_identity import framework_semantic_evidence
        from test_v900_semantic_identity_binding import structured_question
        from validate_model_paper_framework import sha256_text

        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            build_project(ROOT, project, "current")
            framework = project / "模型论文框架.md"
            updated = framework.read_text(encoding="utf-8").replace("not_needed", "question_local")
            framework.write_text(updated, encoding="utf-8")
            identity = framework_semantic_evidence(updated)[0]["Q1"]["identity"]
            path = project / "state/project_state.yaml"
            state = yaml.safe_load(path.read_bytes())
            state["subproblems"]["Q1"].update(structured_question(identity))
            state["paper_framework"]["sha256"] = sha256_text(updated)
            path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            plan = resolve_runtime("code_and_solution", project_root=project, question="Q1",
                                   request="交付问题一的主求解代码", preprocessing_decision="not_needed")
            evidence = plan["assurance"]["artifact_assurance"]["evidence"]
            self.assertTrue(any(row["artifact"] == "locked_model_spec" and row["status"] == "verified"
                                for row in evidence))
            self.assertEqual(plan["reading_plan"]["profile"], "full")
            self.assertIn("preprocessing decision", " ".join(plan["reading_plan"]["reasons"]))

    def test_stage_profiles_require_current_approval_results_and_framework(self):
        for variant in ("identity_drift", "stale_dependency", "stale_framework", "data_drift"):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as tmp:
                project = Path(tmp)
                build_project(ROOT, project, variant)
                options = dict(competition="CUMCM", project_root=project, question="Q1")
                code = resolve_runtime("code_and_solution", request="生成第一问主求解代码", **options)
                self.assertEqual(code["reading_plan"]["profile"], "full")
                writing = resolve_runtime("latex", request="撰写第一问的模型建立和结果", **options)
                sources = {r["path"]: r for r in writing["reading_plan"]["read_now"]}
                runtime = sources["core/writing_runtime_contract.yaml"]
                self.assertEqual(runtime["source_bytes"], runtime["planned_bytes"])

    def test_real_source_chunks_detect_gaps_and_mixed_identity_before_complete_reassembly(self):
        plan = resolve_runtime("problem_analysis")
        _, outputs = self.consume(plan, "modules/01_problem_audit.md", chunk_lines=20)
        chunks = [output["returned_chunk"] for output in outputs]
        ranges = outputs[0]["required_ranges"]
        self.assertGreater(len(chunks), 1)
        self.assertFalse(outputs[0]["all_required_ranges_returned_in_this_response"])
        missing = validate_chunk_coverage(ranges, chunks[:-1])
        self.assertFalse(missing["complete"])
        self.assertTrue(missing["missing_ranges"])
        truncated = deepcopy(chunks)
        truncated[-1]["text"] = ""
        self.assertFalse(validate_chunk_coverage(ranges, truncated)["complete"])
        mixed = deepcopy(chunks)
        mixed[-1]["source_commit"] = "0" * 40
        self.assertFalse(validate_chunk_coverage(ranges, mixed)["complete"])
        self.assertTrue(validate_chunk_coverage(ranges, chunks)["complete"])

    def test_mixed_intent_keeps_conservative_full_sources_after_consumption(self):
        plan = resolve_runtime(["figures", "framework_sync"], request="绘图并修改框架。")
        self.assertEqual(plan["reading_plan"]["profile"], "full")
        self.assertTrue(plan["reading_plan"]["reasons"])
        self.consume(plan, "modules/04_figure_evidence.md")
        self.assertFalse(plan["task_code_execution_allowed"])


if __name__ == "__main__":
    unittest.main()
