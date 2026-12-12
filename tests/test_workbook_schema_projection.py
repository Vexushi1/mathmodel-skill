"""Check generated workbook fields, file ownership and copied offline IO."""
from __future__ import annotations

import ast
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = Path("core/workbook_schema.yaml")
RESULT_IO = Path("templates/code/hsk_pipeline/result_io.py")
BEGIN = b"# BEGIN GENERATED WORKBOOK SCHEMA"
END = b"# END GENERATED WORKBOOK SCHEMA"
OUTPUTS = {
    "BOOTSTRAP": "core/bootstrap.yaml",
    "SKILL_INDEX": "SKILL_FILE_INDEX.md",
    "TEMPLATE_INDEX": "TEMPLATE_INDEX.md",
    "MANIFEST": "MANIFEST.sha256",
    "STAGE_GUIDE": "core/stage_reading_guide.md",
}


def snapshot(root: Path) -> dict:
    return {path.relative_to(root).as_posix():
            (path.read_bytes(), path.stat().st_mtime_ns) if path.is_file() else None
            for path in root.rglob("*")}


def literal_schema(source: bytes) -> dict:
    assignments = [node for node in ast.parse(source).body
                   if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                   and node.target.id == "_FALLBACK_SCHEMA"]
    if len(assignments) != 1:
        raise AssertionError("Expected one _FALLBACK_SCHEMA assignment")
    return ast.literal_eval(assignments[0].value)


def split_region(source: bytes) -> tuple[bytes, bytes, bytes]:
    start = source.index(b"\n", source.index(BEGIN)) + 1
    end = source.index(END, start)
    return source[:start], source[start:end], source[end:]


class WorkbookSchemaProjectionTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "workbook_projection_generator", ROOT / "scripts/generate_indexes.py",
        )
        self.generator = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(self.generator)

    def new_root(self, *, installed=True, registered=True):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.generator.ROOT = root
        for name, relative in OUTPUTS.items():
            setattr(self.generator, name, root / relative)
        self.generator.BOOTSTRAP.parent.mkdir()
        bootstrap = {"skill_version": "11.6.4"}
        if registered:
            bootstrap["authoritative_sources"] = {"workbook": SCHEMA.as_posix()}
        self.generator.BOOTSTRAP.write_text(yaml.safe_dump(bootstrap), encoding="utf-8")
        if installed:
            shutil.copyfile(ROOT / SCHEMA, root / SCHEMA)
            (root / RESULT_IO).parent.mkdir(parents=True)
            shutil.copyfile(ROOT / RESULT_IO, root / RESULT_IO)
        return root

    def read_schema(self, root):
        return yaml.safe_load((root / SCHEMA).read_text(encoding="utf-8"))

    def write_schema(self, root, schema):
        (root / SCHEMA).write_text(
            yaml.safe_dump(schema, allow_unicode=True, sort_keys=False), encoding="utf-8",
        )

    def run_generator(self, *arguments):
        with patch.object(sys, "argv", ["generate_indexes.py", *arguments]), redirect_stdout(io.StringIO()):
            return self.generator.main()

    def assert_projection(self, source, actual):
        self.assertEqual(set(actual), {"global_rules", "capability_contract", "solution_workbook",
                                      "result_analysis_workbook"})
        self.assertEqual(actual["global_rules"],
                         {"empty_worksheet_allowed": source["global_rules"]["empty_worksheet_allowed"]})
        self.assertEqual(set(actual["capability_contract"]), {"allowed", "required_sheets"})
        for field in ("allowed", "required_sheets"):
            self.assertEqual(actual["capability_contract"][field], source["capability_contract"][field])
            self.assertEqual(list(actual["capability_contract"][field]), list(source["capability_contract"][field]))
        for section, groups in (
            ("solution_workbook", ("common_required_sheets", "common_recommended_sheets")),
            ("result_analysis_workbook", ("common_required_sheets", "sheet_schemas")),
        ):
            for group in groups:
                self.assertEqual(list(actual[section][group]), list(source[section][group]))
                for sheet, spec in source[section][group].items():
                    expected = {key: spec[key] for key in ("required_columns", "optional_columns") if key in spec}
                    self.assertEqual(actual[section][group][sheet], expected)
        self.assertEqual(set(actual["solution_workbook"]), {
            "common_required_sheets", "common_recommended_sheets", "objective_profiles", "structure_profiles",
        })
        for group in ("objective_profiles", "structure_profiles"):
            expected = {name: {"required_any": spec["required_any"]}
                        for name, spec in source["solution_workbook"][group].items() if "required_any" in spec}
            self.assertEqual(actual["solution_workbook"][group], expected)
            self.assertEqual(list(actual["solution_workbook"][group]), list(expected))
        section = "result_analysis_workbook"
        self.assertEqual(set(actual[section]), {
            "common_required_sheets", "sheet_schemas", "required_any_sheets", "ordinary_experiment_protocol",
            "ordinary_method_sheets", "comparison_method_sheets",
        })
        for field in ("required_any_sheets", "ordinary_method_sheets", "comparison_method_sheets"):
            self.assertEqual(actual[section][field], source[section][field])
            self.assertEqual(list(actual[section][field]), list(source[section][field]))
        self.assertEqual(actual[section]["ordinary_experiment_protocol"], {
            key: source[section]["ordinary_experiment_protocol"][key]
            for key in ("version", "observation_statuses", "dispositions")
        })

    def assert_failure_preserves_files(self, root, message):
        for relative in ("SKILL_FILE_INDEX.md", "MANIFEST.sha256", "core/full_reading/volumes/999.md"):
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"keep existing output\n")
        for path in root.rglob("*"):
            if path.is_file():
                os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
        before = snapshot(root)
        with self.assertRaisesRegex((ValueError, FileNotFoundError), message):
            self.run_generator()
        self.assertEqual(snapshot(root), before)
        self.assertFalse(self.generator.TEMPLATE_INDEX.exists())

    def test_generated_literal_follows_all_fields_and_source_changes(self):
        root = self.new_root()
        source = self.read_schema(root)
        self.assertEqual(self.run_generator(), 0)
        self.assert_projection(source, literal_schema((root / RESULT_IO).read_bytes()))

        source["global_rules"]["empty_worksheet_allowed"] = True
        capability = source["capability_contract"]
        capability["allowed"].append("requires_projection_evidence")
        capability["required_sheets"]["requires_projection_evidence"] = ["状态明细"]
        solution = source["solution_workbook"]
        solution["common_required_sheets"]["核心指标"]["required_columns"].append("新增依据")
        solution["common_required_sheets"]["核心指标"].pop("optional_columns")
        solution["common_recommended_sheets"]["明细结果"]["optional_columns"].append("新增分组")
        solution["objective_profiles"]["projection_objective"] = {"required_any": ["明细结果"]}
        solution["structure_profiles"]["physical_mechanism"]["required_any"] = ["守恒残差"]
        solution["structure_profiles"]["network"].pop("required_any")
        analysis = source["result_analysis_workbook"]
        analysis["common_required_sheets"]["分析设计"]["required_columns"].append("分析依据")
        analysis["sheet_schemas"]["新增分析表"] = {"required_columns": ["新增列"], "optional_columns": []}
        analysis["required_any_sheets"].append("新增分析表")
        analysis["ordinary_method_sheets"]["projection_method"] = "新增分析表"
        analysis["comparison_method_sheets"]["model_comparison"] = "同模型多算法检验"
        analysis["ordinary_experiment_protocol"].update({
            "version": "2.0.0", "observation_statuses": ["new_observation"], "dispositions": ["new_disposition"],
        })
        self.write_schema(root, source)
        self.assertEqual(self.run_generator(), 0)
        self.assert_projection(source, literal_schema((root / RESULT_IO).read_bytes()))

    def test_copied_generated_io_enforces_new_required_column_and_round_trips(self):
        root = self.new_root()
        source = self.read_schema(root)
        source["solution_workbook"]["common_required_sheets"]["核心指标"]["required_columns"].append("离线依据")
        self.write_schema(root, source)
        self.assertEqual(self.run_generator(), 0)
        with tempfile.TemporaryDirectory() as temporary:
            offline = Path(temporary).resolve()
            self.assertNotIn(ROOT, offline.parents)
            shutil.copyfile(root / RESULT_IO, offline / "result_io.py")
            shutil.copyfile(ROOT / RESULT_IO.parent / "workbook_validation.py", offline / "workbook_validation.py")
            program = '''from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd()))
import result_io as io
assert {path.name for path in Path.cwd().iterdir()} == {"result_io.py", "workbook_validation.py"}
assert Path(io.__file__).resolve().parent == Path.cwd()
assert Path(io.WORKBOOK_VALIDATION.__file__).resolve().parent == Path.cwd()
assert io.load_workbook_schema() is io._FALLBACK_SCHEMA
tables = {
    "运行配置": [{"项目": "stage", "值": "primary"}],
    "核心指标": [{"指标": "残差", "数值": 0}],
    "数据审计": [{"等级": "Info", "检查项": "字段", "信息": "完整", "处理方式": "保留"}],
    "主结果质量门": [{"Verification ID": "PQ-Q1-01", "检查项": "残差", "是否通过": True,
        "证据": "残差为零", "判定关系": "abs<=", "阈值或容差": 1e-8, "实际值": 0,
        "证据工作表": "核心指标", "阈值来源": "solver_tolerance"}],
}
old = io.write_workbook(Path("old.xlsx"), tables)
before = old.read_bytes()
for action in (
    lambda: io.validate_workbook_file(old, "solution"),
    lambda: io.write_workbook(Path("rejected/new.xlsx"), tables, workbook_kind="solution"),
):
    try:
        action()
    except ValueError as exc:
        assert "离线依据" in str(exc), str(exc)
    else:
        raise AssertionError("Copied IO accepted the missing generated column")
assert old.read_bytes() == before
assert not Path("rejected").exists()
tables["核心指标"][0]["离线依据"] = "已核对"
path = io.write_workbook(Path("updated.xlsx"), tables, workbook_kind="solution")
restored = dict(io.validate_workbook_file(path, "solution"))
assert restored["核心指标"].loc[0, "离线依据"] == "已核对"
assert io.read_workbook_tables(path)["核心指标"].loc[0, "数值"] == 0
print("offline projection round trip passed")
'''
            env = {key: value for key, value in os.environ.items()
                   if key not in {"HSK_WORKBOOK_SCHEMA", "PYTHONPATH"}}
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-X", "utf8", "-c", program], cwd=offline, env=env,
                capture_output=True, encoding="utf-8", timeout=45,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip(), "offline projection round trip passed")

    def test_generation_preserves_unowned_bytes_and_check_is_read_only(self):
        for newline in (b"\n", b"\r\n"):
            with self.subTest(newline=newline):
                root = self.new_root()
                source = self.read_schema(root)
                source["solution_workbook"]["common_required_sheets"]["核心指标"]["required_columns"].append("生成差异")
                self.write_schema(root, source)
                target = root / RESULT_IO
                original = target.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
                original = ("# 保留前导  \t\n".encode() + original + b"\n# keep trailing spaces  \t\n").replace(b"\n", newline)
                target.write_bytes(original)
                before = snapshot(root)
                payloads = self.generator.generated_payloads()
                self.assertEqual(snapshot(root), before)
                generated = payloads[target].encode("utf-8")
                self.assertNotEqual(generated, original)
                prefix, body, suffix = split_region(generated)
                old_prefix, _, old_suffix = split_region(original)
                self.assertEqual((prefix, suffix), (old_prefix, old_suffix))
                self.assertNotIn(b"\r", body)
                self.assert_projection(source, literal_schema(generated))
                digest = hashlib.sha256(generated.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()
                old_digest = hashlib.sha256(original.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()
                manifest_entry = f"{digest}  {RESULT_IO.as_posix()}\n"
                self.assertIn(manifest_entry, payloads[self.generator.MANIFEST])
                self.assertNotIn(f"{old_digest}  {RESULT_IO.as_posix()}\n", payloads[self.generator.MANIFEST])
                for index in (self.generator.SKILL_INDEX, self.generator.TEMPLATE_INDEX):
                    self.assertIn(f"`{RESULT_IO.as_posix()}`", payloads[index])
                self.assertEqual(self.run_generator("--check"), 1)
                self.assertEqual(snapshot(root), before)
                self.assertEqual(self.run_generator(), 0)
                self.assertEqual(target.read_bytes(), generated)
                self.assertIn(manifest_entry, self.generator.MANIFEST.read_text(encoding="utf-8"))
                first = snapshot(root)
                self.assertEqual(self.run_generator("--check"), 0)
                self.assertEqual(snapshot(root), first)
                self.assertEqual(self.run_generator(), 0)
                self.assertEqual(
                    {path: entry[0] if entry else None for path, entry in snapshot(root).items()},
                    {path: entry[0] if entry else None for path, entry in first.items()},
                )

    def test_missing_duplicate_or_reversed_markers_fail_before_writes(self):
        for case in ("missing_begin", "missing_end", "duplicate_begin", "duplicate_end", "reversed"):
            with self.subTest(case=case):
                root = self.new_root()
                target = root / RESULT_IO
                original = target.read_bytes()
                if case == "reversed":
                    changed = original.replace(BEGIN, b"MARKER_SWAP").replace(END, BEGIN).replace(b"MARKER_SWAP", END)
                else:
                    marker = BEGIN if case.endswith("begin") else END
                    replacement = b"" if case.startswith("missing") else marker + b"\n" + marker
                    changed = original.replace(marker, replacement)
                target.write_bytes(changed)
                self.assert_failure_preserves_files(root, "ordered workbook schema marker pair")

    def test_registered_or_partial_sources_cannot_be_skipped(self):
        for registered, missing in (
            (True, (SCHEMA,)), (True, (RESULT_IO,)), (True, (SCHEMA, RESULT_IO)),
            (False, (SCHEMA,)), (False, (RESULT_IO,)),
        ):
            with self.subTest(registered=registered, missing=missing):
                root = self.new_root(registered=registered)
                for relative in missing:
                    (root / relative).unlink()
                self.assert_failure_preserves_files(root, "workbook projection source missing")
        for declaration in (None, "core/other_schema.yaml"):
            with self.subTest(declaration=declaration):
                root = self.new_root(installed=False)
                self.generator.BOOTSTRAP.write_text(yaml.safe_dump({
                    "skill_version": "11.6.4", "authoritative_sources": {"workbook": declaration},
                }), encoding="utf-8")
                self.assert_failure_preserves_files(root, "bootstrap workbook authority")

    def test_malformed_schema_fails_before_writes(self):
        cases = (
            ("", [], "string-keyed mapping"),
            ("global_rules.empty_worksheet_allowed", "false", "empty_worksheet_allowed"),
            ("capability_contract.allowed", "has_explicit_constraints", "capability_contract.allowed"),
            ("capability_contract.required_sheets.has_explicit_constraints", "约束违反检查", "required_sheets"),
            ("solution_workbook.common_required_sheets", None, "common_required_sheets"),
            ("solution_workbook.common_required_sheets.核心指标.required_columns", "指标", "required_columns"),
            ("solution_workbook.common_recommended_sheets.明细结果.optional_columns", [1], "optional_columns"),
            ("solution_workbook.objective_profiles.prediction.required_any", "预测明细", "required_any"),
            ("result_analysis_workbook.required_any_sheets", "参数敏感性", "required_any_sheets"),
            ("result_analysis_workbook.ordinary_experiment_protocol.version", 1, "protocol.version"),
            ("result_analysis_workbook.ordinary_experiment_protocol.observation_statuses", [""], "observation_statuses"),
            ("result_analysis_workbook.ordinary_method_sheets.parameter_sensitivity", ["参数敏感性"], "ordinary_method_sheets"),
        )
        for location, value, message in cases:
            with self.subTest(location=location):
                root = self.new_root()
                source = self.read_schema(root)
                if not location:
                    source = value
                else:
                    keys = location.split(".")
                    owner = source
                    for key in keys[:-1]:
                        owner = owner[key]
                    if value is None:
                        owner.pop(keys[-1])
                    else:
                        owner[keys[-1]] = value
                self.write_schema(root, source)
                self.assert_failure_preserves_files(root, message)

    def test_unregistered_root_without_workbook_keeps_original_generation(self):
        root = self.new_root(installed=False, registered=False)
        before = snapshot(root)
        payloads = self.generator.generated_payloads()
        self.assertEqual(set(payloads), {self.generator.SKILL_INDEX, self.generator.TEMPLATE_INDEX,
                                         self.generator.MANIFEST})
        self.assertEqual(snapshot(root), before)
        self.assertEqual(self.run_generator(), 0)
        self.assertEqual(self.run_generator("--check"), 0)
        self.assertFalse((root / SCHEMA).exists())
        self.assertFalse((root / RESULT_IO).exists())
        for path in (self.generator.SKILL_INDEX, self.generator.MANIFEST):
            self.assertNotIn(RESULT_IO.as_posix(), path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
