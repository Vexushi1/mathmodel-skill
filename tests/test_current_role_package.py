"""Package an accepted preprocessing workbook and replay its consuming stage."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import openpyxl
import yaml

from tests.current_receipt_smoke import prepare
from tests.current_receipt_fixture import replace_config, run_python_stage
from tests.current_package_fixture import attach_package_paper, compile_fixture
from tests.current_paper_fixture import scalar_approval, scalar_framework, scalar_identity
from tests.test_current_receipt import run_preprocessing
import validate_code_delivery as delivery
import validate_user_execution as receipts

PACK = Path(__file__).resolve().parents[1] / "scripts/hsk_pack_submission.py"
PRIMARY = Path("问题一求解/问题一求解.py")
PREPROCESSED = "数据预处理/数据预处理结果.xlsx"


def save_state(root, state):
    (root / "state/project_state.yaml").write_text(yaml.safe_dump(state, allow_unicode=True), encoding="utf-8")


class CurrentRolePackageTests(unittest.TestCase):
    def test_generated_input_is_available_in_relocated_package(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            root = base / "原项目"
            prepare(root, backend="python")
            state_path = root / "state/project_state.yaml"
            raw_input = "结果数据表/问题一/问题一求解结果.xlsx"
            candidate = run_preprocessing(root, source_relative=raw_input)
            self.assertEqual(receipts.promote_candidate(root, candidate, write=True), [])
            state = receipts.load_yaml(state_path)
            state["project"]["current_phase"] = "solve_validate"
            identity = scalar_identity(input_source=PREPROCESSED, preprocessing="project_level")
            identity["research_object"] = "Conversion factor x from (mass_kg / 1 kg) * x = mass_g / 1 g"
            identity["data_scope"][0]["role"] = "模型输入 row 2: a = mass_kg / (1 kg), b = mass_g / (1 g)"
            state["subproblems"]["Q1"].update(scalar_approval(identity))
            (root / "模型论文框架.md").write_text(scalar_framework(identity), encoding="utf-8")
            save_state(root, state)

            # Solve mass_kg * x = mass_g on the independently accepted table.
            program = root / PRIMARY
            role = {"role": "model", "kind": "preprocessing_workbook", "format": "xlsx", "sheet": "模型输入", "rows": [2, 2],
                    "fields": [{"name": "mass_kg", "type": "number", "unit": "kg"},
                               {"name": "mass_g", "type": "number", "unit": "g"}]}
            source = program.read_text(encoding="utf-8")
            config = delivery.STAGE_CODE.parse_stage_config(program)[1]
            config["input_roles"] = [role]
            source = replace_config(source, config)
            source = source.replace('row["coefficient"], row["right_hand_side"]', 'row["mass_kg"], row["mass_g"]')
            program.write_text(source, encoding="utf-8")
            issues, config = delivery.validate_script(root, program, "primary")
            self.assertEqual(issues, [])
            delivery.update_state(root, config, program)
            candidate = run_python_stage(root, program, {"model": PREPROCESSED})
            self.assertEqual(receipts.promote_candidate(root, candidate, write=True), [])

            state = receipts.load_yaml(state_path)
            state["subproblems"]["Q1"].update(result_analysis_status="not_required",
                                              result_analysis_requirement_reason="Direct conversion of supplied units.")
            save_state(root, state)
            (root / "数据预处理/data_process.m").write_text(
                "% Synthetic input-audit renderer; native rendering is not asserted.\n"
                "function data_process\n"
                "T = readtable('数据预处理结果.xlsx', 'Sheet', '模型输入');\n"
                "bar(T.mass_g);\n"
                "exportgraphics(gcf, 'input_audit.png');\nend\n",
                encoding="utf-8", newline="\n")
            state = attach_package_paper(root, questions=1, value="1000")
            compile_fixture(root, state)
            (root / ".hsk-inputs.local.json").write_text("{}", encoding="utf-8")
            command = [sys.executable, str(PACK), str(root), "--mode", "reproducibility"]
            result = subprocess.run(command, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            output = root / "submission/reproducibility.zip"
            with zipfile.ZipFile(output) as archive:
                dest = base / "离线项目"
                archive.extractall(dest)
                manifest = yaml.safe_load(archive.read("submission_manifest.yaml"))
                self.assertNotIn(".hsk-inputs.local.json", archive.namelist())
                self.assertFalse(any(p.startswith("_candidates/") for p in archive.namelist()))
                self.assertEqual(archive.read(raw_input), (root / raw_input).read_bytes())
            raw_locator, = (r for r in manifest["input_roles"] if r["scope"] == "preprocessing")
            self.assertEqual(raw_locator["path"], raw_input)
            subprocess.run([sys.executable, str(dest / "数据预处理/数据预处理.py"),
                            "--input", raw_locator["role"] + "=" + raw_locator["path"]],
                           cwd=dest, check=True, capture_output=True)
            preprocessing_replay, = (dest / "_candidates").glob("*/数据预处理结果.xlsx")
            book = openpyxl.load_workbook(preprocessing_replay, read_only=True, data_only=True)
            try:
                self.assertEqual(book["模型输入"]["C2"].value, 1.25)
            finally:
                book.close()
            locator, = (r for r in manifest["input_roles"] if r["scope"] == "Q1/primary")
            self.assertEqual(locator["path"], PREPROCESSED)
            subprocess.run([sys.executable, str(dest / PRIMARY), "--input", locator["role"] + "=" + locator["path"]],
                           cwd=dest, check=True, capture_output=True)
            replay, = (dest / "_candidates").glob("*/问题一求解结果.xlsx")
            book = openpyxl.load_workbook(replay, read_only=True, data_only=True)
            try:
                self.assertEqual(dict(book["核心指标"].values)["解"], 1000)
            finally:
                book.close()

            previous = output.read_bytes()
            member, = state["subproblems"]["Q1"]["solver_execution"]["primary"]["input_members"]
            member.update(distributable=False, acquisition="Recreate from the private source.")
            save_state(root, state)
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertEqual(output.read_bytes(), previous)
            del member["distributable"], member["acquisition"]
            save_state(root, state)
            (root / PREPROCESSED).write_bytes(b"replaced")
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertEqual(output.read_bytes(), previous)
