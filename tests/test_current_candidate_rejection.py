"""Exercise negative run evidence through candidate acceptance and the project transaction."""
import ast
from pathlib import Path
import shutil
import sys
import tempfile
import subprocess
import unittest

import openpyxl
import yaml

from tests import analysis_comparison_smoke as comparison
from tests import current_receipt_smoke as ordinary
from tests.test_solver_backend_end_to_end import file_hash, save_state
import validate_code_delivery as delivery
import validate_user_execution as receipt

TEMPLATES = ordinary.ROOT / "templates/code"


def run_stage(root, code, model):
    config = delivery.STAGE_CODE.parse_stage_config(code)[1]
    output = Path(config["expected_workbook"]).name
    candidates = root / "_candidates"
    previous = set(candidates.glob(f"*/{output}"))
    subprocess.run([sys.executable, str(code), "--input", f"model={model}"],
                   cwd=root, capture_output=True, check=True)
    new_workbook, = set(candidates.glob(f"*/{output}")) - previous
    return new_workbook


def deliver(root, template, name, **updates):
    folder = root / "问题一求解"
    helpers = ["current/stage_run.py", "hsk_pipeline/role_inputs.py"]
    if template == "analysis_comparison.py":
        helpers.append("starter/comparison_numerics.py")
    dependencies = []
    for source in helpers:
        path = folder / Path(source).name
        shutil.copyfile(TEMPLATES / source, path)
        dependencies.append({"path": path.relative_to(root).as_posix(), "sha256": file_hash(path)})
    source = (TEMPLATES / "current" / template).read_text(encoding="utf-8")
    declaration = next(node for node in ast.parse(source).body if isinstance(node, ast.Assign)
                       and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "RUN_CONFIG")
    config = ast.literal_eval(declaration.value)
    config.update(updates, code_dependencies=dependencies)
    if config["stage"] == "primary":
        for key in ("primary_workbook", "primary_workbook_sha256", "analysis_comparison_plan_sha256"):
            config.pop(key, None)
    lines = source.splitlines(keepends=True)
    lines[declaration.lineno - 1:declaration.end_lineno] = [f"RUN_CONFIG = {config!r}\n"]
    code = folder / name
    code.write_text("".join(lines), encoding="utf-8")
    issues, parsed = delivery.validate_script(root, code, config["stage"])
    if issues:
        raise ValueError(issues)
    delivery.update_state(root, parsed, code)
    return code


class CurrentCandidateRejectionTests(unittest.TestCase):
    def test_ordinary_counterexample_rewinds_dependents_and_keeps_accepted_workbook(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state_path = root / "state/project_state.yaml"
            ordinary.prepare(root, "python")
            primary = run_stage(root, root / "问题一求解/问题一求解.py", "model.json")
            self.assertEqual(receipt.promote_candidate(root, primary, write=True), [])
            state = yaml.safe_load(state_path.read_bytes())
            question = state["subproblems"]["Q1"]
            question.update(analysis_methods=["参数敏感性"], result_analysis_requirement_reason="检验系数变化后解的符号")
            save_state(root, state)
            code = deliver(root, "q1_analysis.py", "问题一结果深化分析.py",
                           primary_workbook_sha256=file_hash(primary))
            candidate = run_stage(root, code, "model.json")
            self.assertEqual(receipt.promote_candidate(root, candidate, write=True), [])
            official = root / "问题一求解" / candidate.name
            accepted = official.read_bytes()
            # The observed maximum change is 1.0. A frozen threshold of 2.0
            # produces a real counterexample from the same approved primary.
            code = deliver(root, "q1_analysis.py", "问题一结果深化分析.py", tolerance=2.0,
                           primary_workbook_sha256=file_hash(primary))
            candidate = run_stage(root, code, "model.json")
            state = yaml.safe_load(state_path.read_bytes())
            before = state["subproblems"]["Q1"]
            state["project"]["current_phase"] = "writing_latex"
            state["subproblems"]["Q2"] = {"status": "analyzed", "depends_on": [{"question": "Q1", "kind": "result"}]}
            save_state(root, state)
            original = state_path.read_bytes()

            negative = candidate.read_bytes()
            self.assertIn("存在核心结论未保持", receipt.promote_candidate(root, candidate, write=False))
            self.assertEqual(state_path.read_bytes(), original)
            book = openpyxl.load_workbook(candidate)
            try:
                del book["参数敏感性"]
                book.save(candidate)
            finally:
                book.close()
            self.assertTrue(receipt.promote_candidate(root, candidate, write=True))
            self.assertEqual(state_path.read_bytes(), original)
            candidate.write_bytes(negative)
            self.assertIn("存在核心结论未保持", receipt.promote_candidate(root, candidate, write=True))
            after = yaml.safe_load(state_path.read_bytes())
            q1 = after["subproblems"]["Q1"]
            self.assertEqual(after["project"]["current_phase"], "solve_validate")
            self.assertEqual(q1["analysis_execution_status"], "redo_required")
            self.assertIn("solution_workbook", after["subproblems"]["Q2"]["stale_layers"])
            for field in ("result_analysis_workbook", "artifact_hashes", "validated_artifact_hashes"):
                self.assertEqual(q1[field], before[field])
            self.assertEqual(official.read_bytes(), accepted)
            self.assertEqual(candidate.read_bytes(), negative)

    def test_model_comparison_rewinds_approval_without_publishing_a_workbook(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            state_path = root / "state/project_state.yaml"
            state = comparison.prepare_project(root, "python")
            state["project"]["evidence_format"] = "2.0.0"
            state["data"] = {"active_source_mode": "raw", "sources": [{"name": "model", "path": "input.json"}]}
            save_state(root, state)
            primary_path = "问题一求解/问题一求解结果.xlsx"
            code = deliver(root, "analysis_comparison.py", "问题一求解.py", stage="primary", solver="explicit_qr",
                           expected_workbook=primary_path)
            primary = run_stage(root, code, "input.json")
            self.assertEqual(receipt.promote_candidate(root, primary, write=True), [])
            state = yaml.safe_load(state_path.read_bytes())
            plan_hash = comparison.activate_comparison(root, state, "python")
            code = deliver(root, "analysis_comparison.py", "问题一结果深化分析.py", primary_workbook_sha256=file_hash(primary),
                           analysis_comparison_plan_sha256=plan_hash)
            candidate = run_stage(root, code, "input.json")
            state = yaml.safe_load(state_path.read_bytes())
            q1 = state["subproblems"]["Q1"]
            dispositions = []
            for i, check in enumerate(q1["analysis_comparison"]["checks"], start=1):
                check["disposition_ref"] = f"E{i}"
                dispositions.append({"id": f"E{i}", "status": "current", "method_or_source": check["kind"],
                                     "target_claim": check["target_claim"], "disposition": "support",
                                     "key_finding": "Synthetic holdout predictions compared",
                                     "required_action": "Review holdout claim", "paper_or_figure_anchor": "fixture:case-only"})
            dispositions[0].update(disposition="reject", impact_scope="model_validity", return_stage="model_design")
            q1["analysis_evidence_dispositions"] = dispositions
            save_state(root, state)
            self.assertIn("对照实验处置 E1 否决了模型有效性", receipt.promote_candidate(root, candidate, write=True))
            after = yaml.safe_load(state_path.read_bytes())
            q1 = after["subproblems"]["Q1"]
            self.assertEqual(after["project"]["current_phase"], "model_design")
            self.assertEqual(q1["human_model_approval_status"], "stale")
            self.assertEqual(q1["result_analysis_status"], "redo_required")
            self.assertNotIn("result_analysis_workbook", q1["validated_artifact_hashes"])
            self.assertFalse((root / "问题一求解" / candidate.name).exists())
            self.assertEqual((root / primary_path).read_bytes(), primary.read_bytes())
