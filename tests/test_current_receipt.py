"""Current stage receipts bind actual source, role inputs and the approved experiment."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_code_delivery as delivery
import validate_user_execution as returned
import execution_protocol as protocol


def run_preprocessing(project, *, source_relative="称重.csv"):
    """Instantiate, register and execute the unit-conversion example. Return its candidate."""
    project.mkdir(parents=True, exist_ok=True)
    folder = project / "数据预处理"
    folder.mkdir()
    source = project / source_relative
    source.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix == ".xlsx":
        book = openpyxl.Workbook()
        for row in (("id", "mass_g"), ("P1", 1250), ("P2", 3000)):
            book.active.append(row)
        book.save(source)
        book.close()
    else:
        source.write_text("id,mass_g\nP1,1250\nP2,3000\n", encoding="utf-8")
    state = {"project": {"evidence_format": "2.0.0", "current_phase": "data_preprocessing"},
             "preprocessing": {"decision": "project_level", "covered_raw_sources": [source_relative]},
             "data": {"active_source_mode": "raw", "sources": [{"name": "samples", "path": source_relative}]},
             "subproblems": {}}
    state_path = project / "state/project_state.yaml"
    state_path.parent.mkdir(exist_ok=True)
    state_path.write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")
    deps = []
    for path in (ROOT / "templates/code/current/stage_run.py", ROOT / "templates/code/hsk_pipeline/role_inputs.py"):
        dest = folder / path.name
        shutil.copyfile(path, dest)
        deps.append({"path": dest.relative_to(project).as_posix(), "sha256": hashlib.sha256(dest.read_bytes()).hexdigest()})
    text = (ROOT / "templates/code/current/preprocessing.py").read_text(encoding="utf-8")
    code = folder / "数据预处理.py"
    text = text.replace('"kind": "raw"', '"kind": "raw", "distributable": True')
    if source.suffix == ".xlsx":
        text = text.replace('"format": "csv"', '"format": "xlsx", "sheet": "Sheet"')
    code.write_text(text.replace('"code_dependencies": []', '"code_dependencies": ' + repr(deps)), encoding="utf-8")
    issues, config = delivery.validate_script(project, code, "preprocessing")
    if issues:
        raise ValueError(issues)
    delivery.update_state(project, config, code)
    subprocess.run([sys.executable, str(code), "--input", f"samples={source}"], cwd=project,
                   capture_output=True, text=True, check=True)
    candidate, = (project / "_candidates").glob("*/数据预处理结果.xlsx")
    return candidate


class CurrentReceiptTests(unittest.TestCase):
    def test_delivered_preprocessing_verifies_actual_inputs_and_bundle(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            candidate = run_preprocessing(root)
            path = root / "数据预处理/数据预处理结果.xlsx"
            self.assertEqual(returned.promote_candidate(root, candidate, write=True), [])
            state = returned.load_yaml(root / "state/project_state.yaml")
            saved, = state["preprocessing"]["input_members"]
            self.assertEqual(saved["path"], "称重.csv")
            self.assertEqual(saved["read_policy"]["role"], "samples")
            book = openpyxl.load_workbook(path)
            try:
                rows = dict(book["运行配置"].values)
                self.assertEqual(rows["run_id"], candidate.parent.name)
                self.assertEqual(book["模型输入"]["C2"].value, 1.25)
                row = next(row for row in book["运行配置"] if row[0].value == "input_members")
                row[1].value = "[]"
                book.save(candidate)
            finally:
                book.close()
            self.assertTrue(any("input_members" in item for item in returned.promote_candidate(root, candidate, write=False)))

    def test_stage_generation_and_missing_approved_evidence(self):
        state = {"project": {"evidence_format": "2.0.0"}}
        for version in ("", "1.0.0", "1.4.0"):
            self.assertTrue(protocol.current_format_issues({"run_receipt_protocol_version": version}, state))
            self.assertTrue(protocol.current_format_issues({"run_receipt_version": version}, state, receipt=True))
        for stage, gate in (("primary", protocol.primary_quality_config_issues),
                            ("analysis", protocol.comparison_config_issues), ("analysis", protocol.ordinary_protocol_issues)):
            config = {"stage": stage, "run_receipt_protocol_version": "2.0.0"}
            self.assertEqual(gate(config), [])
            self.assertTrue(gate(config, required=True))

if __name__ == "__main__":
    unittest.main()
