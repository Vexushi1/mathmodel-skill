"""Current stage receipts bind actual source, role inputs and the approved experiment."""
import sys
import tempfile
from pathlib import Path
import unittest

import openpyxl

from tests.current_receipt_fixture import (
    deliver_stage, instantiate_stage, load_state, run_python_stage, save_state,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_code_delivery as delivery
import validate_user_execution as returned
import execution_protocol as protocol


def prepare_preprocessing_project(project, *, source_relative="称重.csv"):
    state = {"project": {"evidence_format": "2.0.0", "current_phase": "data_preprocessing"},
             "preprocessing": {"decision": "project_level", "covered_raw_sources": [source_relative]},
             "data": {"active_source_mode": "raw", "sources": [{"name": "samples", "path": source_relative}]},
             "subproblems": {}}
    save_state(project, state)


def prepare_preprocessing(project, *, source_relative="称重.csv"):
    """Add the unit-conversion stage to an existing project without replacing its State."""
    state = load_state(project)
    if state.get("project", {}).get("evidence_format") != "2.0.0":
        raise ValueError("Preprocessing fixture requires a current project")
    state.setdefault("preprocessing", {}).update(decision="project_level", covered_raw_sources=[source_relative])
    sources = state.setdefault("data", {}).setdefault("sources", [])
    if not any(row.get("path") == source_relative for row in sources):
        sources.append({"name": "samples", "path": source_relative})
    save_state(project, state)
    source = project / source_relative
    source.parent.mkdir(parents=True, exist_ok=True)
    if not source.exists() and source.suffix == ".xlsx":
        book = openpyxl.Workbook()
        for row in (("id", "mass_g"), ("P1", 1250), ("P2", 3000)):
            book.active.append(row)
        book.save(source)
        book.close()
    elif not source.exists():
        source.write_text("id,mass_g\nP1,1250\nP2,3000\n", encoding="utf-8")
    template = ROOT / "templates/code/current/preprocessing.py"
    roles = delivery.STAGE_CODE.parse_stage_config(template)[1]["input_roles"]
    roles[0]["distributable"] = True
    if source.suffix == ".xlsx":
        roles[0].update(format="xlsx", sheet="Sheet")
    code, _, _ = instantiate_stage(project, template, "数据预处理/数据预处理.py", updates={"input_roles": roles})
    deliver_stage(project, code)
    return code, {"samples": source}


def run_preprocessing(project, *, source_relative="称重.csv"):
    """Instantiate, register and execute the unit-conversion example. Return its candidate."""
    if not (project / "state/project_state.yaml").exists():
        prepare_preprocessing_project(project, source_relative=source_relative)
    code, bindings = prepare_preprocessing(project, source_relative=source_relative)
    return run_python_stage(project, code, bindings)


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
                for sheet in ("预处理参数", "预处理方法证据"):
                    self.assertEqual(book[sheet]["A2"].value, "克转千克")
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
