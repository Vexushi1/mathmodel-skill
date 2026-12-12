"""Cross-layer regressions for the eleven-issue repair; no user task execution."""
from __future__ import annotations

from copy import deepcopy
import base64
import hashlib
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]

import read_stage
from reading_plan import validate_chunk_coverage
from resolve_runtime import resolve_runtime
from runtime_assurance import ProjectStateShapeError
import workflow_plan
import plot_backend
import sync_project
from reading_plan_cases import build_project
from test_v900_semantic_identity_binding import identity, structured_question, framework
from test_sync_project import write_state, framework_text
import generate_mechanism_drawio as GENERATOR
from drawio_case import base_spec


def file_bytes(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class ActionAndProjectionTests(unittest.TestCase):
    def test_review_carrier_is_not_an_authoring_intent(self):
        for request in ("终审 LaTeX 论文，只审查，不修改", "审稿 Word 论文", "只审查 LaTeX，不修改", "请审查数学建模论文",
                        "审查Python绘图脚本，只读", "审阅MATLAB代码，给出修改建议，不修改文件",
                        "审查Word论文并生成修改建议", "审阅LaTeX论文并生成一份审查报告", "给Word论文评分",
                        "生成审查报告", "生成 Word 论文审查报告"):
            with self.subTest(request=request):
                plan = resolve_runtime(request=request, competition="CUMCM")
                self.assertEqual(plan["intents"], ["review"])
                self.assertIn("review_report", plan["terminal_outputs"])
                self.assertFalse({"docx_draft", "latex_source", "compiled_pdf"}.intersection(plan["terminal_outputs"]))
                self.assertFalse(any("--write" in gate["command"] for gate in plan["pre_delivery_gates"]))

    def test_explicit_edit_conflict_fails_and_negated_review_still_writes(self):
        with self.assertRaisesRegex(ValueError, "review-only"):
            resolve_runtime("latex", request="只审查 LaTeX，不修改")
        plan = resolve_runtime(request="不审稿，生成 Word 草稿")
        self.assertEqual(plan["intents"], ["docx"])
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_bytes())
        self.assertFalse(workflow_plan.review_only_request("不修改模型，只调整图例", router))
        self.assertFalse(workflow_plan.review_only_request("审查后同步项目状态", router))
        scoring_model = resolve_runtime("full_solution", request="求解评分模型", solver_backend="auto")
        self.assertEqual(scoring_model["intents"], ["full_solution"])

    def test_full_workflow_request_with_named_stages_stops_at_model_approval(self):
        for request in (
            "全流程",
            "请按全流程，先审题，最后终审",
            "请完成数学建模全流程，最后终审",
            "请按完整流程，先审题，再分析变量、假设、目标函数和约束，最后终审",
            "请按全流程，先审题，再梳理变量、假设、目标函数和约束",
        ):
            with self.subTest(request=request):
                plan = resolve_runtime(request=request)
                self.assertEqual(plan["intents"], ["full_workflow"])
                self.assertEqual(plan["pause_state"], "awaiting_model_approval")
                self.assertNotIn("modules/06_review_delivery.md", plan["modules"])
                self.assertFalse(plan["task_code_execution_allowed"])

    def test_full_workflow_request_preserves_explicit_intent_contracts(self):
        request = "请按全流程，先审题，最后终审"
        plan = resolve_runtime("full_workflow", request=request)
        self.assertEqual(plan["intents"], ["full_workflow"])
        self.assertEqual(plan["pause_state"], "awaiting_model_approval")
        self.assertEqual(resolve_runtime("problem_analysis", request=request)["intents"],
                         ["problem_analysis"])
        self.assertEqual(resolve_runtime(["problem_analysis", "full_workflow"], request=request)["intents"],
                         ["problem_analysis", "full_workflow"])

    def test_review_of_a_workflow_does_not_request_its_execution(self):
        for request in (
            "请审阅这个全流程，只给意见",
            "只审查全流程，不修改",
            "请按全流程审查方案，只给意见",
            "只给意见，请按全流程，最后终审",
            "请按全流程，最后终审，只给意见",
            "请不要执行全流程，只审阅方案",
            "请按全流程，先审题，最后终审，不要执行全流程",
            "按完整流程，为什么要先审题和终审？",
            "最后终审",
        ):
            with self.subTest(request=request):
                plan = resolve_runtime(request=request)
                self.assertEqual(plan["intents"], ["review"])
                self.assertIn("review_report", plan["terminal_outputs"])
                self.assertFalse(any("--write" in gate["command"] for gate in plan["pre_delivery_gates"]))
        with self.assertRaisesRegex(ValueError, "review-only"):
            resolve_runtime("full_workflow", request="只审查全流程，不修改")

    def test_a_request_limited_to_problem_analysis_stops_after_that_stage(self):
        for request in ("不要执行全流程，只审题", "请按完整流程，只做审题"):
            with self.subTest(request=request):
                plan = resolve_runtime(request=request)
                self.assertEqual(plan["intents"], ["problem_analysis"])
                self.assertIsNone(plan["pause_state"])

    def test_workflow_descriptions_do_not_introduce_inference_keywords(self):
        for request in ("完整流程", "比赛流程", "我运行一个数学建模比赛主要的大致流程是什么"):
            with self.subTest(request=request):
                with self.assertRaisesRegex(ValueError, "no workflow intent resolved"):
                    resolve_runtime(request=request)

    def test_workflow_mention_preserves_existing_independent_action_pairs(self):
        cases = (
            ("修改图表，并编写 LaTeX 论文正文（供完整流程文档留存）", ["figures", "latex"]),
            ("进行模型检验，同时编写 LaTeX 论文正文（供完整流程文档留存）", ["validation", "latex"]),
        )
        for request, expected in cases:
            with self.subTest(request=request):
                self.assertEqual(resolve_runtime(request=request)["intents"], expected)
                self.assertEqual(resolve_runtime(expected, request=request)["intents"], expected)

    def test_python_and_matlab_plot_requests(self):
        for text in ("Python绘图", "Python 绘图", "请用Python绘图", "python  绘图", "MATLAB绘图"):
            self.assertEqual(resolve_runtime(request=text)["intents"], ["figures"])

    def test_all_solver_plot_preprocessing_analysis_role_combinations(self):
        output = yaml.safe_load((ROOT / "core/output_contract.yaml").read_bytes())
        manifest = yaml.safe_load((ROOT / "core/module_manifest.yaml").read_bytes())
        router = yaml.safe_load((ROOT / "core/workflow_router.yaml").read_bytes())
        module_outputs = manifest["modules"]["figure_evidence"]["outputs"]
        terminal_outputs = router["routing"]["figures"]["terminal_outputs"]
        for roles in (module_outputs, terminal_outputs):
            self.assertTrue({"figure_scripts", "preprocessing_plot_script"} <= set(roles))
            self.assertFalse(set(roles) & {"matlab_scripts", "plot_scripts", "preprocessing_matlab_script",
                                          "preprocessing_python_plot_script"})
        self.assertIn("result_figures", module_outputs)
        self.assertNotIn("result_figures", terminal_outputs)
        self.assertNotIn("selected_backend_outputs", manifest["modules"]["figure_evidence"])
        self.assertNotIn("project_plotting_outputs", router["routing"]["figures"])
        for solver, plot, decision, analysis in itertools.product(
            ("python", "matlab"), ("python", "matlab"),
            ("not_needed", "question_local", "project_level"), ("required", "not_required"),
        ):
            with self.subTest(solver=solver, plot=plot, decision=decision, analysis=analysis):
                state = {"execution": {"solver_backend": solver},
                         "plotting": {"backend": plot, "selection_reason": "synthetic whole-project choice"},
                         "preprocessing": {"decision": decision}, "subproblems": {"Q1": {"result_analysis_status": analysis}}}
                roles = plot_backend.project_figure_roles(
                    terminal_outputs, output, plot, decision)
                expected = "plot_scripts" if plot == "python" else "matlab_scripts"
                other = "matlab_scripts" if plot == "python" else "plot_scripts"
                self.assertIn(expected, roles)
                self.assertNotIn(other, roles)
                self.assertEqual("preprocessing_figures" in roles, decision == "project_level")
                selected_preprocessing = ("preprocessing_python_plot_script" if plot == "python"
                                          else "preprocessing_matlab_script")
                other_preprocessing = ("preprocessing_matlab_script" if plot == "python"
                                       else "preprocessing_python_plot_script")
                self.assertEqual(selected_preprocessing in roles, decision == "project_level")
                self.assertNotIn(other_preprocessing, roles)
                self.assertFalse(set(roles) & {"figure_scripts", "preprocessing_plot_script"})
                required = sync_project.stage_requirements("figures", output, state)
                self.assertIn(expected, required)
                self.assertNotIn(other, required)
                self.assertEqual(selected_preprocessing in required, decision == "project_level")
                self.assertNotIn(other_preprocessing, required)
                if analysis == "not_required":
                    self.assertNotIn("result_analysis_code", required)
                    self.assertNotIn("result_analysis_workbook", required)

    def test_actual_project_plan_and_read_source_agree(self):
        commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        manuals = {
            "python": ("templates/plot/python/README.md", "## 预览与导出"),
            "matlab": ("templates/matlab/README.md", "## MATLAB 配色与排版参数"),
        }
        for backend in ("python", "matlab"):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                build_project(ROOT, root, "current")
                path = root / "state/project_state.yaml"
                state = yaml.safe_load(path.read_bytes())
                if backend == "python":
                    q = state["subproblems"]["Q1"]
                    q.pop("matlab_script")
                    script = root / "问题一求解/q1_plot.py"
                    script.write_text("# synthetic source; not executed\n", encoding="utf-8")
                    q["plot_script"] = script.relative_to(root).as_posix()
                    script_hash = hashlib.sha256(script.read_bytes()).hexdigest()
                    q["validated_artifact_hashes"]["plot_script"] = script_hash
                    state["plotting"] = {"backend": "python", "selection_reason": "synthetic whole-project choice"}
                    path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
                    contradictory = file_bytes(root)
                    with self.assertRaisesRegex(ProjectStateShapeError, "ambiguous dual current Figure identities") as caught:
                        resolve_runtime("figures", request="只改配色和线宽", project_root=root, question="Q1")
                    self.assertIn("current Figure script/hash conflicts with project backend", str(caught.exception))
                    self.assertEqual(file_bytes(root), contradictory)
                    for field in ("artifact_hashes", "validated_artifact_hashes"):
                        q[field].pop("matlab_script")
                        q[field]["plot_script"] = script_hash
                    path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
                before = file_bytes(root)
                plan = resolve_runtime("figures", request="只改配色和线宽", project_root=root, question="Q1")
                expected = "plot_scripts" if backend == "python" else "matlab_scripts"
                self.assertIn(expected, plan["terminal_outputs"])
                self.assertNotIn("preprocessing_matlab_script", plan["terminal_outputs"])
                for field in ("available_after_modules", "available_after_plan"):
                    self.assertEqual(plan[field], sorted(set(plan[field])), (backend, field))
                    self.assertIn(expected, plan[field])
                    self.assertNotIn("figure_scripts", plan[field])
                terminal = [expected, "figure_contracts", "approved_figures", "model_paper_framework"]
                self.assertEqual(plan["module_terminal_outputs"], terminal)
                self.assertEqual(plan["terminal_outputs"],
                                 [*terminal, "semantic_governance_report", "project_state", "sync_report"])
                self.assertEqual(plan["runtime_plan"]["terminal_outputs"], plan["terminal_outputs"])
                reading = plan["reading_plan"]
                self.assertEqual(reading["profile"], "figure_style")
                handbook, heading = manuals[backend]
                available = {row["path"] for row in reading["conditional"]}
                self.assertEqual(available.intersection(path for path, _ in manuals.values()), {handbook})
                section = read_stage.extract(plan, ROOT, commit, "conditional", handbook,
                                             condition=f"{backend}_plot_api_in_scope", heading=heading)
                self.assertEqual(section["resolution"], "exact")
                ranges = section["required_ranges"]
                source = (ROOT / handbook).read_text(encoding="utf-8").splitlines()
                self.assertEqual(source[ranges[-1][0] - 1], heading)
                self.assertLessEqual(ranges[-1][0] + 1, ranges[-1][1])
                self.assertEqual(file_bytes(root), before)

    def test_missing_optional_pack_falls_back_without_missing_loads(self):
        original = Path.is_file
        original_exists = Path.exists
        absent = ROOT / "packs/competition/cumcm.md"
        with (mock.patch.object(Path, "is_file", lambda p: False if p == absent else original(p)),
              mock.patch.object(Path, "exists", lambda p: False if p == absent else original_exists(p))):
            for intent in ("new_problem_design", "latex"):
                plan = resolve_runtime(intent, competition="CUMCM")
                self.assertNotIn("packs/competition/cumcm.md", plan["load_order"])
                self.assertIn("packs/competition/auto.md", plan["load_order"])
                self.assertTrue(plan["resource_fallbacks"])
        with mock.patch.object(workflow_plan, "resolve_competition_pack", return_value="../unsafe.md"):
            with self.assertRaisesRegex(ValueError, "escapes"):
                workflow_plan.available_competition_pack("CUMCM", {})
        with tempfile.TemporaryDirectory(dir=ROOT / "packs/competition") as directory:
            relative = Path(directory).relative_to(ROOT).as_posix()
            with mock.patch.object(workflow_plan, "resolve_competition_pack", return_value=relative):
                with self.assertRaisesRegex(ValueError, "not a file"):
                    workflow_plan.available_competition_pack("CUMCM", {})


class CurrentPlanReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()

    def test_stale_version_fingerprint_and_stage_selection_are_rejected(self):
        plan = resolve_runtime("latex", competition="CUMCM")
        for mutation in ("version", "fingerprint", "stages", "schema"):
            changed = deepcopy(plan)
            if mutation == "version":
                changed["version"] = "10.26.2"
            elif mutation == "fingerprint":
                changed["reading_plan"]["authority_fingerprint"]["sha256"] = "0" * 64
            elif mutation == "stages":
                changed["reading_plan"]["delegated_writing_sequence"]["authoring_sequence"][0]["read_now"] = []
            else:
                changed["reading_plan"]["schema_version"] = "unknown"
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, "rerun resolve_runtime"):
                read_stage.extract(changed, ROOT, self.commit, "read_now", "core/hsk_core_policy.md")

    def test_figure_and_review_read_project_backend_selection(self):
        for intent in ("figures", "review"):
            plan = resolve_runtime(intent)
            path = "modules/04_figure_evidence.md"
            first = read_stage.extract(plan, ROOT, self.commit, "read_now", path, chunk_lines=4096)
            chunks = [first["returned_chunk"]]
            for index in range(1, first["chunk_count"]):
                out = read_stage.extract(plan, ROOT, self.commit, "read_now", path, chunk_lines=4096, chunk_index=index)
                chunks.append(out["returned_chunk"])
            coverage = validate_chunk_coverage(first["required_ranges"], chunks, expected_source=(ROOT / path).read_bytes())
            self.assertTrue(coverage["complete"], coverage)
            selected = "".join(chunk["text"] for chunk in chunks)
            self.assertIn("选定统一的 Python 或 MATLAB 绘图后端", selected)
            self.assertIn("与数值求解后端分别选择", selected)

    def test_project_sources_keep_separate_snapshot_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            build_project(ROOT, project, "current")
            plan = resolve_runtime("figures", request="只改配色和线宽", project_root=project, question="Q1")
            before = file_bytes(project)
            for path in ("模型论文框架.md", "state/project_state.yaml", "问题一求解/q1_plot.m"):
                with self.subTest(path=path):
                    first = read_stage.extract(plan, ROOT, self.commit, "read_now", path, project_root=project, chunk_lines=50)
                    native = read_stage.extract(plan, ROOT, self.commit, "read_now", str(Path(path)),
                                                project_root=project, chunk_lines=50)
                    self.assertEqual(first["source_identity"], native["source_identity"])
                    chunks = [first["returned_chunk"]] + [
                        read_stage.extract(plan, ROOT, self.commit, "read_now", path, project_root=project,
                                           chunk_lines=50, chunk_index=i)["returned_chunk"]
                        for i in range(1, first["chunk_count"])
                    ]
                    self.assertIsNone(first["source_identity"]["selected_commit"])
                    self.assertEqual(first["source_identity"]["skill_source_commit"], self.commit)
                    self.assertTrue(validate_chunk_coverage(first["required_ranges"], chunks)["complete"])
                    for field in ("source_sha256", "project_root", "project_snapshot"):
                        altered = deepcopy(chunks)
                        altered[0][field] = None
                        self.assertFalse(validate_chunk_coverage(first["required_ranges"], altered)["complete"])
            self.assertEqual(file_bytes(project), before)
            with self.assertRaisesRegex(ValueError, "project-root"):
                read_stage.extract(plan, ROOT, self.commit, "read_now", "模型论文框架.md")
            state = project / "state/project_state.yaml"
            state.write_bytes(state.read_bytes() + b"\n# same generation, changed bytes\n")
            with self.assertRaisesRegex(ValueError, "snapshot changed"):
                read_stage.extract(plan, ROOT, self.commit, "read_now", "模型论文框架.md", project_root=project)


class MechanismScopeTests(unittest.TestCase):
    def make_project(self, root):
        write_state(root, phase="model_design")
        path = root / "state/project_state.yaml"
        state = yaml.safe_load(path.read_bytes())
        model = identity()
        model["preprocessing_decision"] = "not_needed"
        q = state["subproblems"]["Q1"]
        q.update(structured_question(model), framework_section="### Q1：第一问")
        state["preprocessing"] = {"decision": "not_needed", "status": "not_applicable"}
        text = framework_text().replace("### Q1\n", framework(model).split("# 模型论文框架\n\n", 1)[1])
        (root / "模型论文框架.md").write_text(text, encoding="utf-8")
        state["paper_framework"]["sha256"] = sync_project.sha256_text(text)
        spec = base_spec()
        spec["semantic_anchors"]["code"] = []
        image = b'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="10" height="10"/></svg>'
        xml = GENERATOR.generate_drawio(spec)
        artifact = spec["artifact"]
        artifact.update(preview="figures/preview/q1_occlusion.svg", final_exports=["figures/q1_occlusion.svg"],
                        spec_sha256=GENERATOR.canonical_spec_sha256(spec), drawio_sha256=hashlib.sha256(xml).hexdigest(),
                        preview_sha256=hashlib.sha256(image).hexdigest(), validation_status="passed", visual_review_status="approved_for_paper")
        for relative, data in ((artifact["preview"], image), (artifact["final_exports"][0], image), (artifact["editable_source"], xml)):
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        (root / artifact["spec_source"]).write_text(yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8")
        state["artifacts"]["approved_figures"] = artifact["final_exports"]
        path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
        return spec

    def test_current_model_only_diagram_no_numeric_artifacts_and_no_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_project(root)
            before = file_bytes(root)
            plan = resolve_runtime("editable_mechanism_diagram", project_root=root, question="Q1")
            self.assertEqual(plan["delivery_scope"], "mechanism")
            self.assertNotIn("figure_evidence:solution_workbook", plan["missing_prerequisites"])
            for artifact in ("figure_scripts", "preprocessing_plot_script", "matlab_scripts", "plot_scripts",
                             "preprocessing_matlab_script", "preprocessing_python_plot_script", "result_figures", "sync_report"):
                self.assertNotIn(artifact, plan["available_after_plan"])
                self.assertNotIn(artifact, plan["terminal_outputs"])
            self.assertIn("mechanism_delivery_report", plan["terminal_outputs"])
            report = sync_project.synchronize(root, delivery_scope="mechanism", write=True)
            self.assertEqual(report["status"], "passed", report["issues"])
            self.assertFalse(report["write"])
            self.assertEqual(file_bytes(root), before)
            mixed = resolve_runtime(["editable_mechanism_diagram", "figures"], project_root=root, question="Q1")
            self.assertEqual(mixed["delivery_scope"], "figures")
            self.assertIn("figure_evidence:solution_workbook", mixed["missing_prerequisites"])
            model_only = resolve_runtime(["editable_mechanism_diagram", "framework_sync"], project_root=root, question="Q1")
            self.assertEqual(model_only["delivery_scope"], "mechanism")
            self.assertNotIn("figure_evidence:solution_workbook", model_only["missing_prerequisites"])

    def test_numeric_evidence_and_unreviewed_preview_cannot_use_exemption(self):
        for mutation in ("numeric", "review", "preview", "approval", "export"):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                spec = self.make_project(root)
                if mutation == "numeric":
                    spec["semantic_anchors"]["result_evidence"] = ["问题一求解结果.xlsx#核心指标"]
                elif mutation == "review":
                    spec["artifact"]["visual_review_status"] = "pending"
                elif mutation == "preview":
                    (root / spec["artifact"]["preview"]).write_bytes(b"not a preview")
                elif mutation == "approval":
                    path = root / "state/project_state.yaml"
                    state = yaml.safe_load(path.read_bytes())
                    state["subproblems"]["Q1"]["approved_semantic_identity_hash"] = "0" * 64
                    path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
                else:
                    (root / spec["artifact"]["final_exports"][0]).unlink()
                (root / spec["artifact"]["spec_source"]).write_text(yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8")
                self.assertEqual(sync_project.synchronize(root, delivery_scope="mechanism")["status"], "failed")
            output = yaml.safe_load((ROOT / "core/output_contract.yaml").read_bytes())
            self.assertIn("solution_workbook", sync_project.stage_requirements("figures", output))

    def test_replaced_export_at_approved_path_is_not_the_reviewed_surface(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            artifact = self.make_project(root)["artifact"]
            exported = artifact["final_exports"][0]
            (root / exported).write_text('<svg xmlns="http://www.w3.org/2000/svg">'
                                         '<text>预测流量 357.2 千辆</text></svg>', encoding="utf-8")
            before = file_bytes(root)
            for selected in (None, artifact["spec_source"]):
                report = sync_project.synchronize(root, delivery_scope="mechanism", mechanism_spec=selected)
                self.assertEqual(report["status"], "failed")
                self.assertEqual(report["export_evidence_required"], [exported])
                self.assertEqual(report["observed_sources"][artifact["preview"]], artifact["preview_sha256"])
            self.assertEqual(file_bytes(root), before)

    def test_alternate_format_uses_existing_question_figure_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            spec = self.make_project(root)
            artifact = spec["artifact"]
            alternate = "figures/q1_occlusion.png"
            png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42"
                                   "mP8/x8AAwMCAO+jUyoAAAAASUVORK5CYII=")
            (root / alternate).write_bytes(png)
            artifact["final_exports"].append(alternate)
            (root / artifact["spec_source"]).write_text(yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8")
            state_path = root / "state/project_state.yaml"
            state = yaml.safe_load(state_path.read_bytes())
            state["artifacts"]["approved_figures"].append(alternate)
            question = state["subproblems"]["Q1"]
            framing = root / "模型论文框架.md"
            original = framing.read_text(encoding="utf-8")
            text = original.replace("## 图表证据链", f"| Figure ID |\n|---|\n| {spec['figure_id']} |\n\n"
                                    f"## 图表证据链\n\n| 图号 | 导出文件 |\n|---|---|\n"
                                    f"| {spec['figure_id']} | {alternate} |")
            framing.write_text(text, encoding="utf-8", newline="\r\n")
            state["paper_framework"]["sha256"] = sync_project.sha256_text(text)
            state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            options = {"delivery_scope": "mechanism", "mechanism_spec": artifact["spec_source"]}
            unbound = sync_project.synchronize(root, **options)
            self.assertEqual(unbound["export_evidence_required"], [alternate])
            bundle = sync_project.combined_hash([root / alternate], root)
            for field in ("artifact_hashes", "validated_artifact_hashes"):
                question.setdefault(field, {})["figure_bundle"] = bundle
            state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            before = file_bytes(root)
            bound = sync_project.synchronize(root, **options)
            self.assertEqual(bound["status"], "passed", bound["issues"])
            raw_framework_hash = hashlib.sha256(framing.read_bytes()).hexdigest()
            self.assertNotEqual(raw_framework_hash, state["paper_framework"]["sha256"])
            self.assertEqual(bound["observed_sources"][framing.name], raw_framework_hash)
            self.assertEqual(file_bytes(root), before)
            (root / alternate).write_bytes(png + b"updated export metadata")
            changed = sync_project.synchronize(root, **options)
            self.assertEqual(changed["status"], "failed")
            self.assertEqual(changed["export_evidence_required"], [alternate])

    def test_expected_question_and_selected_spec_must_match(self):
        import semantic_identity

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            first = self.make_project(root)
            state_path = root / "state/project_state.yaml"
            state = yaml.safe_load(state_path.read_bytes())
            model = dict(identity(), question="Q2", preprocessing_decision="not_needed",
                         research_object="独立的运输成本问题")
            section = framework(model).split("# 模型论文框架\n\n", 1)[1].replace("Q1", "Q2").replace("第一问", "第二问")
            framing = root / "模型论文框架.md"
            text = framing.read_text(encoding="utf-8").replace("## 图表证据链", section + "\n## 图表证据链")
            framing.write_text(text, encoding="utf-8", newline="\r\n")
            state["paper_framework"]["sha256"] = sync_project.sha256_text(text)
            inspected = semantic_identity.inspect_question_semantics(semantic_identity.question_sections(text)["Q2"], "Q2")
            q2 = deepcopy(state["subproblems"]["Q1"])
            q2.update(framework_section="### Q2：第二问", semantic_text_hash=inspected["semantic_text_hash"])
            for key in ("semantic_identity_hash", "validated_semantic_identity_hash", "approved_semantic_identity_hash"):
                q2[key] = semantic_identity.semantic_identity_hash(model)
            state["subproblems"]["Q2"] = q2
            state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
            self.assertIn("locked_model_spec", sync_project.RUNTIME_ASSURANCE.hydrate_project_context(
                root, "Q2")["verified_artifacts"])
            selected = first["artifact"]["spec_source"]
            before = file_bytes(root)
            for expected, status in (("Q1", "passed"), ("Q2", "failed")):
                report = sync_project.synchronize(root, delivery_scope="mechanism", mechanism_spec=selected,
                                                  mechanism_question=expected)
                self.assertEqual(report["status"], status, report["issues"])
                self.assertEqual(report["mechanism_question"], expected)
                if expected == "Q2":
                    self.assertTrue(any("Q1" in issue and "Q2" in issue for issue in report["issues"]))
            for path, expected in ((None, "Q1"), (selected, "Q01")):
                with self.assertRaises(ValueError):
                    sync_project.synchronize(root, delivery_scope="mechanism", mechanism_spec=path, mechanism_question=expected)
            self.assertEqual(file_bytes(root), before)
