from hashlib import sha256
from pathlib import Path
import tempfile
import sys
import unittest

import openpyxl
from openpyxl.styles import Font

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import stage_inputs as inputs
from question_dependency_gate import _role_data_edge


class RoleInputTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / "站点.xlsx"
        self.rows = [["编号", "需水量", "旁注"], ["A", 20, "一"], ["B", 40, "二"]]
        self.write_rows(self.rows)
        self.role = {"kind": "raw", "role": "demand", "format": "xlsx", "sheet": "台账",
                     "fields": [{"name": "编号", "type": "text", "unit": "1"},
                                {"name": "需水量", "type": "number", "unit": "m3"}],
                     "keys": ["编号"], "distributable": True}
        self.config = {"stage": "primary", "run_receipt_protocol_version": "2.0.0", "input_roles": [self.role]}
        self.state = {"project": {"evidence_format": "2.0.0"},
                      "data": {"sources": [{"name": "demand", "path": self.path.name}]}}

    def write_rows(self, rows):
        wb = openpyxl.Workbook()
        wb.active.title = "台账"
        for row in rows:
            wb.active.append(row)
        wb.save(self.path)
        wb.close()

    def read(self):
        return inputs.observe_inputs(self.root, self.config, self.state)

    def test_candidate_read_and_trusted_relocated_resave(self):
        snap = inputs.capture_roles([self.role], {"demand": self.path})
        self.assertEqual(snap.values["demand"].iloc[:, 1].tolist(), [20, 40])
        old = self.read()
        wire = old["input_members"][0]
        self.assertEqual((wire["columns"], wire["first_data_row"], wire["last_data_row"]), (["编号", "需水量"], 2, 3))
        new = self.root / "换盘" / "交付表.xlsx"
        new.parent.mkdir()
        self.path.rename(new)
        self.path = new
        self.state["data"]["sources"][0]["path"] = "换盘/交付表.xlsx"
        self.assertEqual(self.read()["semantic_data_sha256"], old["semantic_data_sha256"])
        wb = openpyxl.load_workbook(new)
        wb.active["A1"].font = Font(bold=True)
        wb.active["C2"] = "未选的旁注"
        wb.save(new)
        wb.close()
        observed = inputs.reobserve_accepted_roles(self.root, old["trusted_members"], self.state)
        self.assertEqual(observed["issues"], [])
        self.assertEqual(observed["semantic_data_sha256"], old["semantic_data_sha256"])
        self.assertNotEqual(observed["data_sha256"], old["data_sha256"])
        self.assertTrue(observed["trusted_members"][0]["distributable"])
        self.assertEqual(observed["observed_sources"]["project"], {"换盘/交付表.xlsx": sha256(new.read_bytes()).hexdigest()})

    def test_key_type_unit_role_order_and_scope(self):
        base = self.read()
        for rows in ([self.rows[0], self.rows[2], self.rows[1]], [self.rows[0], ["A", 21, ""], self.rows[2]]):
            self.write_rows(rows)
            self.assertTrue(inputs.reobserve_accepted_roles(self.root, base["trusted_members"], self.state)["issues"])
        for value in ("20", True, "=10+10"):
            self.write_rows([self.rows[0], ["A", value, ""], self.rows[2]])
            with self.assertRaises(ValueError):
                self.read()
        self.write_rows([self.rows[0], self.rows[1], self.rows[1]])
        with self.assertRaisesRegex(ValueError, "key"):
            self.read()
        self.write_rows(self.rows)
        for attr, value in (("keys", []), ("rows", [2, 2]), ("fields", [self.role["fields"][0], dict(self.role["fields"][1], unit="L")])):
            spec = dict(self.role, **{attr: value})
            self.assertNotEqual(inputs.observe_role_inputs(self.root, {"input_roles": [spec]}, self.state)["semantic_data_sha256"],
                                base["semantic_data_sha256"])
        self.state["data"]["sources"][0]["name"] = "supply"
        self.role["role"] = "supply"
        self.assertNotEqual(self.read()["semantic_data_sha256"], base["semantic_data_sha256"])

    def test_format_sensitive_and_no_typed_baseline_fall_back_to_bytes(self):
        for spec in (dict(self.role, format_sensitive=True), {"role": "demand", "kind": "raw", "format": "xlsx", "sheet": "台账"}):
            snap = inputs.capture_roles([spec], {"demand": self.path})
            self.assertNotIn("canonical_value_sha256", snap.trusted_members[0])

    def test_mutation_after_read(self):
        snap = inputs.capture_roles([self.role], {"demand": self.path})
        self.path.write_bytes(b"replacement")
        self.assertEqual(snap.values["demand"].iloc[0, 1], 20)
        with self.assertRaisesRegex(ValueError, "changed"):
            snap.verify_current()

    def test_aux_covered_source_and_accepted_artifact(self):
        old = self.read()
        self.state["preprocessing"] = {"decision": "project_level", "status": "accepted", "quality_status": "passed",
                                       "input_members": old["trusted_members"], "covered_raw_sources": [self.path.name],
                                       "workbook": "accepted.xlsx",
                                       "workbook_sha256": sha256(b"accepted").hexdigest()}
        generated = self.root / "accepted.xlsx"
        generated.write_bytes(b"accepted")
        aux = self.root / "另存.xlsx"
        wb = openpyxl.load_workbook(self.path)
        wb.active["A1"].font = Font(bold=True)
        wb.save(aux)
        wb.close()
        self.state["data"]["sources"].append({"name": "weather", "path": aux.name})
        roles = [{"role": "base", "kind": "preprocessing_workbook", "format": "bytes"},
                 {"role": "weather", "kind": "auxiliary", "format": "bytes"}]
        config = dict(self.config, input_roles=roles)
        self.assertIn("repeats", " ".join(inputs.observe_inputs(self.root, config, self.state)["issues"]))
        aux.write_bytes(b"actual independent weather")
        self.assertEqual(inputs.observe_inputs(self.root, config, self.state)["issues"], [])
        self.state["preprocessing"]["covered_raw_sources"].append(aux.name)
        with self.assertRaisesRegex(ValueError, "verified preprocessing"):
            inputs.observe_inputs(self.root, config, self.state)
        self.state["preprocessing"]["covered_raw_sources"].pop()
        # Even altered bytes at a covered source path cannot become an auxiliary.
        self.state["data"]["sources"][-1]["path"] = self.path.name
        self.path.write_bytes(b"changed raw data")
        self.assertIn("repeats", " ".join(inputs.observe_inputs(self.root, config, self.state)["issues"]))
        relocated = self.root / "raw-renamed.xlsx"
        self.path.rename(relocated)
        self.state["data"]["sources"][0]["path"] = relocated.name
        self.state["data"]["sources"][-1]["path"] = aux.name
        self.assertEqual(inputs.observe_inputs(self.root, config, self.state)["issues"], [])
        generated.write_bytes(b"repacked artifact")
        self.assertIn("workbook bytes", " ".join(inputs.observe_inputs(self.root, config, self.state)["issues"]))
        generated.unlink()
        with self.assertRaises(inputs.InputUnavailableError) as result:
            inputs.observe_inputs(self.root, config, self.state)
        self.assertIn("semantic_auxiliary_data_sha256", result.exception.observation)

    def test_real_data_edge_uses_accepted_roles(self):
        first = self.read()
        self.state["subproblems"] = {"Q1": {"data_hash": first["semantic_data_sha256"],
                                            "solver_execution": {"primary": {"input_members": first["trusted_members"]}}}}
        seen = {"project": {}, "skill": {}}
        self.assertIsNone(_role_data_edge(self.root, self.state, "Q1", self.config, seen))
        self.assertIn(self.path.name, seen["project"])
        self.write_rows([self.rows[0], ["A", 50, ""], self.rows[2]])
        self.assertIn("changed", _role_data_edge(self.root, self.state, "Q1", self.config, {"project": {}, "skill": {}}))


if __name__ == "__main__":
    unittest.main()
