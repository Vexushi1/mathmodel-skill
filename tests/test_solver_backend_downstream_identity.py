"""Executed current Python chains and separate source-only MATLAB anchor checks."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "scripts", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
import stage_code
import sync_project as sync
from claim_consumption import formal_paper_gate
from stage_inputs import observe_inputs
from submission_requirements import reproducibility_requirements
from validate_model_paper_framework import _implementation_anchor_issues
from tests.test_audit_package_completeness import archive, VALIDATOR
from tests.current_package_fixture import attach_package_paper, compile_fixture
from tests.current_paper_fixture import scalar_approval, scalar_framework, scalar_identity
from tests.current_receipt_fixture import (
    deliver_stage, file_hash, instantiate_stage, load_state, promote_stage,
    replace_config, run_python_stage, save_state,
)
from tests.test_sync_project import write_state
from tests.test_solver_backend_preprocessing import MODEL_ROLE, prepare_model_preprocessing
from tests import test_v781_algorithm_closure as trace_fixture


def stage_fixture(root, entry, question, backend, stage, paths):
    """Bind real current source for static checks; callers execute and promote separately."""
    root = Path(root).resolve()
    name = stage_code.question_name(question)
    number = stage_code.question_number(question)
    filename = ((name + ("求解.py" if stage == "primary" else "结果深化分析.py")) if backend == "python"
                else f"q{number}_{'solver' if stage == 'primary' else 'analysis'}.m")
    roles = [{"role": "model", "kind": "raw", "format": "bytes", "distributable": True}]
    if len(paths) > 1:
        roles.append({"role": "upstream", "kind": "raw", "format": "xlsx", "sheet": "核心指标",
                      "keys": ["指标"], "fields": [{"name": "指标", "type": "text", "unit": "1"},
                                                {"name": "数值", "type": "number", "unit": "1"}],
                      "distributable": True})
    config = {"stage": stage, "problem_name": name, "solver_backend": backend,
              "run_receipt_protocol_version": "2.0.0", "input_roles": roles,
              "solver": "direct_scalar_equation", "random_seed": 0, "tolerance": 1e-10,
              "iteration_or_time_limit": "direct",
              "expected_workbook": f"{name}求解/{name}{'求解结果' if stage == 'primary' else '结果深化分析'}.xlsx"}
    if stage == "analysis":
        config.update(solver="analytic_parameter_sweep", iteration_or_time_limit=3)
        config["primary_workbook"] = entry["solution_workbook"]
        config["primary_workbook_sha256"] = entry["validated_artifact_hashes"]["solution_workbook"]
    template = (ROOT / "tests/fixtures/solver_backends/python_primary.py" if backend == "python" and stage == "primary"
                else ROOT / f"templates/code/current/q1_{'solver' if stage == 'primary' else 'analysis'}.{'py' if backend == 'python' else 'm'}")
    code, config, _ = instantiate_stage(root, template, f"{name}求解/{filename}", updates=config)
    source = code.read_text(encoding="utf-8")
    if backend == "matlab":
        source = source.replace(f"q1_{'solver' if stage == 'primary' else 'analysis'}(bindings)", f"{code.stem}(bindings)", 1)
    source += "\n# def ghost():\n" if backend == "python" else "\n% function ghost()\n"
    code.write_text(source, encoding="utf-8", newline="\n")
    fingerprint = stage_code.stage_code_fingerprint(root, code, config["code_dependencies"])
    field = "code" if stage == "primary" else "result_analysis_code"
    entry[field] = code.relative_to(root).as_posix()
    entry[f"{stage}_code_sha256"] = fingerprint["entry_sha256"]
    entry.setdefault("solver_execution", {}).setdefault(stage, {})["bundle_sha256"] = fingerprint["bundle_sha256"]
    entry.setdefault("artifact_hashes", {})[f"{stage}_code"] = fingerprint["entry_sha256"]
    return code, config


def model_identity(question):
    identity = scalar_identity(question, input_source="input.json")
    if question != "Q1":
        identity["data_scope"].append({"id": "D2", "source": "问题一求解/问题一求解结果.xlsx", "role": "accepted upstream solution"})
        identity["parameters"] = [{"id": "P1", "symbol": "a", "unit": "1"},
                                  {"id": "P2", "symbol": "upstream_Q1", "unit": "1"}]
        identity["objective"]["expression"] = "a*x=upstream_Q1"
        identity["dependencies"] = [{"question": "Q1", "kind": "result", "selector": "核心指标/解"}]
    return identity


def initial_state(root, backend):
    root = Path(root).resolve()
    (root / "input.json").write_text(
        '{"coefficient":2,"right_hand_side":6,"sensitivity_coefficients":[1.5,2,3]}', encoding="utf-8")
    write_state(root)
    state = load_state(root)
    state["execution"] = {"solver_backend": backend,
                          "solver_backend_selection_reason": "Whole-project scalar equation fixture"}
    state["preprocessing"] = {"decision": "not_needed", "status": "not_applicable", "quality_status": "not_applicable"}
    state["data"] = {"sources": [{"name": "model", "path": "input.json", "role": "raw input"}]}
    entry = state["subproblems"]["Q1"]
    entry.update(selected_model="a*x=b", classification={"objective": "explanation", "structures": []})
    entry["capabilities"]["requires_equilibrium_residual"] = True
    save_state(root, state)
    return state


def source_project_fixture(root, backends=("matlab",)):
    """Current source identity only; no MATLAB or mixed project is numerically accepted."""
    root = Path(root).resolve()
    state = initial_state(root, backends[0])
    baseline = deepcopy(state["subproblems"]["Q1"])
    for number, backend in enumerate(backends, 1):
        question = f"Q{number}"
        state["subproblems"][question] = deepcopy(baseline)
        stage_fixture(root, state["subproblems"][question], question, backend, "primary", ["input.json"])
    save_state(root, state)
    return state


def record_summaries(root, state):
    root = Path(root).resolve()
    sections = []
    for question, entry in state["subproblems"].items():
        heading = f"### {question}：测试"
        section = scalar_framework(model_identity(question)).split("\n\n", 1)[1]
        section = section[section.index("\n") + 1:]
        section = heading + "\n\n- 算法流程呈现：`not_needed`\n\n" + section
        entry["framework_section"] = heading
        if entry.get("solution_workbook"):
            book = openpyxl.load_workbook(root / entry["solution_workbook"], read_only=True, data_only=True)
            try:
                value = dict(book["核心指标"].iter_rows(min_row=2, values_only=True))["解"]
            finally:
                book.close()
            section = section.replace("待求解。", f"实算解为 {value}。\n- 证据位置：{entry['solution_workbook']}/核心指标/解")
            entry.update(result_summary_status="current", result_summary_anchor="#### 结果摘要",
                         artifacts_stale=False, stale_layers=[])
        sections.append(section)
    framework = root / "模型论文框架.md"
    framework.write_text("# 模型论文框架\n\n> 本文件只保留当前有效项目事实。\n\n## 当前有效口径\n\n"
                         "## 各问模型与结果\n\n" + "\n".join(sections) + "\n## 图表证据链\n\n## 待办与缺口\n",
                         encoding="utf-8", newline="\n")
    for entry in state["subproblems"].values():
        digest = sync.framework_section_hash(framework, entry["framework_section"])
        for key in (("artifact_hashes", "validated_artifact_hashes") if entry.get("solution_workbook") else ("artifact_hashes",)):
            entry[key]["framework"] = digest
    save_state(root, state)


def project_fixture(root, backends=("python",), *, analysis=False):
    root = Path(root).resolve()
    if not backends or any(backend != "python" for backend in backends):
        raise ValueError("Use source_project_fixture for static MATLAB checks; accepted MATLAB requires native CI")
    state = initial_state(root, "python")
    baseline = deepcopy(state["subproblems"]["Q1"])
    for number, backend in enumerate(backends, 1):
        question = f"Q{number}"
        state["subproblems"][question] = deepcopy(baseline)
        identity = model_identity(question)
        state["subproblems"][question].update(scalar_approval(identity), selected_model=identity["objective"]["expression"],
            depends_on=[{"question": item["question"], "kind": item["kind"]} for item in identity["dependencies"]])
        paths, bindings = ["input.json"], {"model": root / "input.json"}
        if number > 1:
            upstream = state["subproblems"]["Q1"]["solution_workbook"]
            state["data"]["sources"].append({"name": "upstream", "path": upstream, "role": "accepted Q1 result"})
            paths.append(upstream)
            bindings["upstream"] = root / upstream
        code, _ = stage_fixture(root, state["subproblems"][question], question, backend, "primary", paths)
        record_summaries(root, state)
        deliver_stage(root, code)
        candidate = run_python_stage(root, code, bindings)
        issues, _, state = promote_stage(root, candidate)
        if issues:
            raise AssertionError(issues)
        state["subproblems"][question].update(result_analysis_status="not_required",
            result_analysis_requirement_reason="The exact scalar equation needs no additional analysis")
        save_state(root, state)
    if analysis:
        entry = state["subproblems"]["Q1"]
        entry.update(result_analysis_status="pending", analysis_methods=["参数敏感性"],
                     result_analysis_requirement_reason="Check the supplied coefficient scenarios")
        code, _ = stage_fixture(root, entry, "Q1", "python", "analysis", ["input.json"])
        save_state(root, state)
        deliver_stage(root, code)
        candidate = run_python_stage(root, code, {"model": root / "input.json"})
        issues, _, state = promote_stage(root, candidate)
        if issues:
            raise AssertionError(issues)
    record_summaries(root, state)
    return state


def package_fixture(root, state):
    """Add the current paper/Figure chain without replacing numerical qualification."""
    root = Path(root).resolve()
    original = deepcopy(state)
    retained = {relative: (root / relative).read_bytes() for relative in (
        "问题一求解/q1_plot.m", "figures/q1_f01.png") if (root / relative).is_file()}
    framework = root / "模型论文框架.md"
    text = framework.read_text(encoding="utf-8")
    framework.write_text(text.replace("## 图表证据链\n\n## 待办与缺口", "## 待办与缺口"),
                         encoding="utf-8", newline="\n")
    save_state(root, state)
    bound = attach_package_paper(root, 1)
    figure_entry = deepcopy(bound["subproblems"]["Q1"])
    bound["subproblems"] = original["subproblems"]
    entry = bound["subproblems"]["Q1"]
    entry.setdefault("matlab_script", figure_entry["matlab_script"])
    for field in ("artifact_hashes", "validated_artifact_hashes"):
        for key in ("matlab_script", "figure_bundle"):
            entry.setdefault(field, {}).setdefault(key, figure_entry[field][key])
    bound["artifacts"] = {**original.get("artifacts", {}),
                          "compiled_pdf": "final_latex/main.pdf", "latex_source": "final_latex/main.tex",
                          "figures": bound["artifacts"]["figures"],
                          "approved_figures": bound["artifacts"]["approved_figures"]}
    for relative, raw in retained.items():
        (root / relative).write_bytes(raw)
    (root / "final_latex/main.pdf").write_bytes(b"Synthetic collection fixture; not compiled")
    state.clear()
    state.update(bound)
    save_state(root, state)
    if formal_paper_gate(root)["status"] == "passed":
        compile_fixture(root, state)


def shared_trace_fixture(root, state, *, q2_anchor=None, q2_link="A1", extra_rows=""):
    root = Path(root).resolve()
    backend = state["execution"]["solver_backend"]
    anchors = {
        question: entry["code"] + "#" + ("main" if backend == "python" else f"q{question[1:]}_solver")
        for question, entry in state["subproblems"].items()
    }
    if q2_anchor is not None:
        anchors["Q2"] = q2_anchor
    text = trace_fixture.TestV781AlgorithmClosure.shared_framework(anchors, extra_rows=extra_rows)
    text = trace_fixture.TestV781AlgorithmClosure.current_framework(text)
    prefix, q2 = text.split("### Q2：测试", 1)
    q2 = q2.replace("- 关联 Algorithm ID：`A1`", f"- 关联 Algorithm ID：{q2_link}")
    text = prefix + "### Q2：测试" + q2
    for question, entry in state["subproblems"].items():
        entry.update(framework_section=f"### {question}：测试", result_summary_anchor="#### 结果摘要")
        model = scalar_framework(model_identity(question)).split("#### 当前模型口径", 1)[1].split("#### 结果摘要", 1)[0]
        heading = f"### {question}：测试"
        start = text.index(heading)
        marker = text.index("#### 结果摘要", start)
        text = text[:marker] + "#### 当前模型口径" + model + text[marker:]
        text = text.replace(f"{question}.result.current", f"{question}.result.current\n- 证据位置：{entry['solution_workbook']}/核心指标/解")
    framework = root / "模型论文框架.md"
    framework.write_text(text, encoding="utf-8")
    for entry in state["subproblems"].values():
        digest = sync.framework_section_hash(framework, entry["framework_section"])
        for key in ("artifact_hashes", "validated_artifact_hashes"):
            entry[key]["framework"] = digest
    save_state(root, state)
    return anchors


class DownstreamInputIdentityTests(unittest.TestCase):
    def test_unchanged_same_backend_inputs_survive_sync_without_mutating_delivery(self):
        for backends in (("python", "python"),):
            with self.subTest(backends=backends), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = project_fixture(root, backends)
                (root / "unrelated_report.json").write_text("{}", encoding="utf-8")
                before = (root / "state/project_state.yaml").read_bytes()
                report = sync.synchronize(root)
                self.assertEqual(report["state_transitions"], [])
                self.assertEqual(before, (root / "state/project_state.yaml").read_bytes())
                for question, entry in state["subproblems"].items():
                    observed = report["questions"][question]
                    self.assertEqual(observed["artifact_hashes"]["data"], entry["validated_data_hash"])
                    self.assertEqual(observed["issues"], [])
                delivered = deepcopy(state["subproblems"]["Q2"])
                sync._apply_snapshot_to_state(root, state, report["questions"]["Q2"])
                for key in ("solver_execution", "data_hash", "validated_data_hash", "validated_artifact_hashes"):
                    self.assertEqual(state["subproblems"]["Q2"][key], delivered[key])

    def test_mixed_history_cannot_be_accepted_as_current_project(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = project_fixture(root, ("python", "python"))
            package_fixture(root, state)
            gate = formal_paper_gate(root)
            self.assertEqual(gate["status"], "passed", gate["issues"])
            required, issues = reproducibility_requirements(root, state)
            self.assertEqual(issues, [], issues)
            workbooks = {}
            for entry in state["subproblems"].values():
                self.assertEqual(entry["primary_execution_status"], "accepted")
                self.assertIn(entry["code"], required)
                self.assertIn(entry["solution_workbook"], required)
                workbooks[entry["solution_workbook"]] = (root / entry["solution_workbook"]).read_bytes()

            # Register a conflicting source without executing or accepting MATLAB.
            stage_fixture(root, state["subproblems"]["Q2"], "Q2", "matlab", "primary", ["input.json"])
            save_state(root, state)
            report = sync.synchronize(root)
            self.assertEqual(report["status"], "failed", report["issues"])
            self.assertTrue(any("Q2.primary" in item and "suffix" in item for item in report["issues"]),
                            report["issues"])
            _, issues = reproducibility_requirements(root, state)
            self.assertTrue(any("项目数值后端" in item for item in issues), issues)
            for relative, original in workbooks.items():
                self.assertEqual((root / relative).read_bytes(), original)

    def test_actual_raw_and_upstream_workbook_changes_invalidate_correct_inputs(self):
        for changed, expected in (("input.json", {"Q1", "Q2"}), ("问题一求解/问题一求解结果.xlsx", {"Q2"})):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                project_fixture(root, ("python", "python"))
                if changed.endswith(".xlsx"):
                    book = openpyxl.load_workbook(root / changed)
                    book["核心指标"]["B2"] = 4
                    book.save(root / changed)
                    book.close()
                else:
                    with (root / changed).open("ab") as handle:
                        handle.write(b" ")
                report = sync.synchronize(root)
                sources = {row["source"] for row in report["state_transitions"] if row["event"] == "data_changed"}
                self.assertEqual(sources, expected)

    def test_repacked_upstream_workbook_keeps_the_downstream_table_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = project_fixture(root, ("python", "python"))
            upstream = root / state["subproblems"]["Q1"]["solution_workbook"]
            before = file_hash(upstream)
            book = openpyxl.load_workbook(upstream)
            book["核心指标"]["B2"].number_format = "0.0000"
            book.save(upstream)
            book.close()
            self.assertNotEqual(file_hash(upstream), before)
            report = sync.synchronize(root)
            events = {(row["source"], row["event"]) for row in report["state_transitions"]}
            self.assertNotIn(("Q2", "data_changed"), events)
            self.assertEqual(report["questions"]["Q2"]["artifact_hashes"]["data"],
                             state["subproblems"]["Q2"]["validated_data_hash"])

    def test_missing_modern_input_fails_without_falling_back_to_global_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            project_fixture(root)
            (root / "input.json").unlink()
            (root / "other.json").write_text("{}", encoding="utf-8")
            report = sync.synchronize(root)
            self.assertNotIn("data", report["questions"]["Q1"]["artifact_hashes"])
            self.assertTrue(any("输入文件不存在" in item for item in report["issues"]))
            self.assertIn("data_changed", [row["event"] for row in report["state_transitions"]])

    def test_analysis_invalid_distinct_inputs_never_replace_primary_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = project_fixture(root, analysis=True)
            package_fixture(root, state)
            gate = formal_paper_gate(root)
            self.assertEqual(gate["status"], "passed", gate["issues"])
            required, issues = reproducibility_requirements(root, state)
            self.assertEqual(issues, [], issues)
            entry = state["subproblems"]["Q1"]
            self.assertIn(entry["result_analysis_code"], required)
            self.assertIn(entry["result_analysis_workbook"], required)
            primary_workbook = root / entry["solution_workbook"]
            original_primary = primary_workbook.read_bytes()
            (root / "analysis.json").write_text("{}", encoding="utf-8")
            state["data"]["sources"].append({"name": "analysis_model", "path": "analysis.json", "role": "changed analysis input"})
            code = root / entry["result_analysis_code"]
            _, config = stage_code.parse_stage_config(code)
            config["input_roles"] = [{"role": "analysis_model", "kind": "raw", "format": "bytes"}]
            code.write_text(replace_config(code.read_text(encoding="utf-8"), config), encoding="utf-8", newline="\n")
            save_state(root, state)
            report = sync.synchronize(root)
            self.assertTrue(any("analysis" in item for item in report["issues"]), report["issues"])
            self.assertEqual(report["questions"]["Q1"]["artifact_hashes"]["data"], entry["data_hash"])
            self.assertNotIn("data_changed", [row["event"] for row in report["state_transitions"]])
            self.assertEqual(entry["primary_execution_status"], "accepted")
            _, issues = reproducibility_requirements(root, state)
            self.assertTrue(any("analysis" in item for item in issues), issues)
            self.assertEqual(primary_workbook.read_bytes(), original_primary)

    def test_project_level_observation_binds_the_accepted_bytes_and_read_table(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            code, _, bindings = prepare_model_preprocessing(root)
            candidate = run_python_stage(root, code, bindings)
            issues, path, state = promote_stage(root, candidate)
            self.assertEqual(issues, [])
            digest = file_hash(path)
            state["execution"] = {"solver_backend": "python", "solver_backend_selection_reason": "Accepted preprocessing consumer"}
            save_state(root, state)
            code, config, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_solver.py",
                "问题一求解/问题一求解.py", updates={"input_roles": [MODEL_ROLE]})
            deliver_stage(root, code)
            candidate = run_python_stage(root, code, {"model": path})
            issues, _, state = promote_stage(root, candidate)
            self.assertEqual(issues, [])
            observation = observe_inputs(root, config, state)
            entry = state["subproblems"]["Q1"]
            self.assertEqual(entry["validated_data_hash"], observation["semantic_data_sha256"])
            self.assertEqual(observation["trusted_members"][0]["byte_sha256"], digest)
            self.assertNotEqual(entry["validated_data_hash"], digest)
            self.assertEqual(observation["issues"], [])
            with path.open("ab") as handle:
                handle.write(b" ")
            self.assertIn("accepted preprocessing workbook bytes have changed", observe_inputs(root, config, state)["issues"])

    def test_legacy_10_is_readable_but_cannot_become_current_sync(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = project_fixture(root, ("python",))
            state.pop("execution")
            entry = state["subproblems"]["Q1"]
            code = root / entry["code"]
            code.write_text("RUN_CONFIG = {'run_receipt_protocol_version':'1.0.0'}\n", encoding="utf-8")
            entry.pop("solver_execution")
            entry["primary_code_sha256"] = file_hash(code)
            for key in ("artifact_hashes", "validated_artifact_hashes"):
                entry[key]["primary_code"] = file_hash(code)
            save_state(root, state)
            before = (root / "state/project_state.yaml").read_bytes()
            report = sync.synchronize(root)
            self.assertEqual((root / "state/project_state.yaml").read_bytes(), before)
            self.assertTrue(any("项目数值后端" in item for item in report["issues"]))
            historical = sync._snapshot_question(root, "问题一", entry,
                sync.load_yaml(sync.DEFAULT_SCHEMA_PATH), report["data_hash"], None)
            self.assertNotIn("data", historical["artifact_hashes"])

    def test_input_path_validation_and_declared_identity_are_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = project_fixture(root)
            _, config = stage_code.parse_stage_config(root / state["subproblems"]["Q1"]["code"])
            for path in ("", "../outside.json", str(root / "input.json"), "state", "missing.json", "INPUT.json"):
                changed = deepcopy(state)
                changed["data"]["sources"][0]["path"] = path
                with self.subTest(path=path), self.assertRaises(ValueError):
                    observe_inputs(root, config, changed)
            for sources in ([], state["data"]["sources"] * 2):
                changed = deepcopy(state)
                changed["data"]["sources"] = sources
                with self.subTest(sources=sources), self.assertRaises(ValueError):
                    observe_inputs(root, config, changed)
            observation = observe_inputs(root, config, state)
            self.assertEqual(observation["issues"], [])
            self.assertEqual(observation["semantic_data_sha256"], state["subproblems"]["Q1"]["validated_data_hash"])
            for field, value in (("data_paths", ["input.json"]), ("data_sha256", "0" * 64),
                                 ("data_identity_mode", "combined")):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    observe_inputs(root, {**config, field: value}, state)


class DownstreamPackageAndTraceTests(unittest.TestCase):
    def test_shared_algorithm_checks_each_executed_questions_real_code(self):
        for backend in ("python",):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = project_fixture(root, (backend, backend))
                anchors = shared_trace_fixture(root, state)
                cases = (
                    ("own current function", anchors["Q2"], "A1", False),
                    ("missing code", "", "A1", True),
                    ("borrowed Q1 code", anchors["Q1"], "A1", True),
                    ("nonexistent function", state["subproblems"]["Q2"]["code"] + "#missing_function", "A1", True),
                    ("missing association", anchors["Q2"], "", True),
                )
                for case, anchor, link, rejected in cases:
                    with self.subTest(case=case):
                        shared_trace_fixture(root, state, q2_anchor=anchor, q2_link=link)
                        issues = sync.contract_preflight_issues(
                            root, "design", root / "state/project_state.yaml", root / "模型论文框架.md",
                            sync.load_yaml(sync.DEFAULT_OUTPUT_CONTRACT_PATH),
                            candidate_state=state, question_scope={"Q2"},
                        )
                        self.assertEqual(bool(issues), rejected, issues)
                        if rejected:
                            self.assertTrue(any("implementation" in issue or "关联 Algorithm ID" in issue for issue in issues), issues)

    def test_another_algorithm_keeps_its_inline_anchor_instead_of_a1_question_binding(self):
        for backend in ("python",):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = project_fixture(root, (backend, backend))
                anchors = shared_trace_fixture(root, state)
                for anchor, rejected in ((anchors["Q2"], False), ("", True),
                                         (state["subproblems"]["Q2"]["code"] + "#missing_a2", True)):
                    with self.subTest(anchor=anchor):
                        row = f"| A2 | Q2 | validator | y | check y | final | F1 | checked | residual | {anchor} | stepwise | current |"
                        shared_trace_fixture(root, state, extra_rows=row)
                        issues = sync.contract_preflight_issues(
                            root, "design", root / "state/project_state.yaml", root / "模型论文框架.md",
                            sync.load_yaml(sync.DEFAULT_OUTPUT_CONTRACT_PATH),
                            candidate_state=state, question_scope={"Q2"},
                        )
                        self.assertEqual(bool(issues), rejected, issues)
                        if rejected:
                            self.assertTrue(any("A2" in issue and "implementation" in issue for issue in issues), issues)

    def test_shared_algorithm_preserves_upstream_input_but_requires_own_output_workbook(self):
        for backend in ("python",):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = project_fixture(root, (backend, backend))
                shared_trace_fixture(root, state)
                q1, q2 = state["subproblems"]["Q1"], state["subproblems"]["Q2"]
                _, config = stage_code.parse_stage_config(root / q2["code"])
                observed = observe_inputs(root, config, state)
                self.assertEqual(observed["issues"], [])
                self.assertIn(q1["solution_workbook"], observed["paths"])
                self.assertNotEqual(q1["solution_workbook"], q2["solution_workbook"])
                report = sync.synchronize(root)
                self.assertEqual(report["questions"]["Q2"]["issues"], [], report)
                self.assertEqual(report["questions"]["Q2"]["solution_workbook"], q2["solution_workbook"])
                self.assertEqual(report["questions"]["Q2"]["artifact_hashes"]["data"], q2["validated_data_hash"])
                q2["solution_workbook"] = q1["solution_workbook"]
                save_state(root, state)
                report = sync.synchronize(root)
                self.assertIsNone(report["questions"]["Q2"]["solution_workbook"], report)
                self.assertTrue(any("solution_workbook不是当前阶段标准工作簿" in issue for issue in report["questions"]["Q2"]["issues"]), report)

    def test_current_package_requires_inputs_and_their_trusted_source_binding(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = project_fixture(root, analysis=True)
            package_fixture(root, state)
            required, issues = reproducibility_requirements(root, state)
            self.assertEqual(issues, [])
            self.assertIn("input.json", required)
            self.assertEqual(VALIDATOR.validate_package(root, archive(root))["status"], "passed")
            report = VALIDATOR.validate_package(root, archive(root, omit=["input.json"]))
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("input.json" in item for item in report["issues"]))
            state.pop("data")
            save_state(root, state)
            _, issues = reproducibility_requirements(root, state)
            self.assertTrue(any("trusted data.sources" in item for item in issues), issues)
            with self.assertRaisesRegex(SystemExit, "trusted data.sources"):
                archive(root)

    def test_package_detects_changed_input_and_does_not_invent_not_required_analysis(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = project_fixture(root)
            package_fixture(root, state)
            required, issues = reproducibility_requirements(root, state)
            self.assertEqual(issues, [])
            self.assertFalse(any("analysis" in name or "深化分析" in name for name in required))
            package = archive(root)
            (root / "input.json").write_text("changed", encoding="utf-8")
            report = VALIDATOR.validate_package(root, package)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("input" in item or "输入" in item for item in report["issues"]), report["issues"])

    def test_missing_or_unsafe_declared_input_blocks_both_sync_and_package(self):
        for path in ("", "missing.json", "../outside.json", "state"):
            with self.subTest(path=path), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = project_fixture(root)
                package_fixture(root, state)
                package = archive(root)
                state["data"]["sources"][0]["path"] = path
                save_state(root, state)
                report = sync.synchronize(root)
                self.assertNotIn("data", report["questions"]["Q1"]["artifact_hashes"])
                self.assertTrue(any("输入身份" in item for item in report["issues"]))
                self.assertEqual(VALIDATOR.validate_package(root, package)["status"], "failed")

    def test_source_anchors_check_real_functions_and_lines_in_both_backends(self):
        for backend in ("python", "matlab"):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                state = source_project_fixture(root, (backend,))
                entry = state["subproblems"]["Q1"]
                symbol = "main" if backend == "python" else "q1_solver"
                for target, rejected in ((symbol, False), ("missing_function", True), ("ghost", True), ("999999", True)):
                    issues = _implementation_anchor_issues(entry["code"] + "#" + target, entry, root,
                                                          project_backend=backend)
                    self.assertEqual(bool(issues), rejected, issues)
                    if rejected:
                        self.assertTrue(any("implementation" in issue for issue in issues))
                code = root / entry["code"]
                with code.open("a", encoding="utf-8") as handle:
                    handle.write("\n# changed\n" if backend == "python" else "\n% changed\n")
                issues = _implementation_anchor_issues(entry["code"] + "#" + symbol, entry, root,
                                                      project_backend=backend)
                self.assertTrue(any("SHA-256与已交付" in issue for issue in issues))
                self.assertNotEqual(entry.get("primary_execution_status"), "accepted")
                self.assertNotIn("validated_bundle_sha256", entry["solver_execution"]["primary"])

    def test_free_text_history_cannot_replace_registered_current_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state = project_fixture(root, ("python",))
            state.pop("execution")
            entry = state["subproblems"]["Q1"]
            entry.pop("solver_execution")
            code = root / entry["code"]
            code.write_text("def solve_fixture():\n    return 3\n", encoding="utf-8")
            entry.update(primary_code_sha256=file_hash(code), framework_section="### Q1：测试", result_summary_anchor="#### 结果摘要")
            text = trace_fixture.TestV781AlgorithmClosure.framework("stepwise", "A1", "stepwise", python_anchor="historical solve description")
            (root / "模型论文框架.md").write_text(text, encoding="utf-8")
            for key in ("artifact_hashes", "validated_artifact_hashes"):
                entry[key].update(primary_code=file_hash(code), framework=sync.framework_section_hash(root / "模型论文框架.md", entry["framework_section"]))
            issues = sync.contract_preflight_issues(root, "design", root / "state/project_state.yaml",
                root / "模型论文框架.md", sync.load_yaml(sync.DEFAULT_OUTPUT_CONTRACT_PATH), candidate_state=state)
            self.assertTrue(any("backend" in issue or "后端" in issue for issue in issues), issues)
            self.assertTrue(_implementation_anchor_issues("historical solve description", entry, root))
            self.assertEqual(_implementation_anchor_issues("historical solve description", {}, root), [])


if __name__ == "__main__":
    unittest.main()
