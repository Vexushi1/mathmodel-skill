"""Capture a user-run stage and publish its workbook to a fresh candidate directory."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import platform
import time
from uuid import uuid4

import openpyxl
from role_inputs import capture_roles, role_bindings_cli


def bounded(root, relative):
    path = root / relative
    if Path(relative).is_absolute() or ".." in Path(relative).parts or path != path.resolve():
        raise ValueError(f"Use a project-relative path: {relative}")
    return path


def source_identity(root, code, config):
    entry = code.relative_to(root).as_posix()
    files = {entry: sha256(code.read_bytes()).hexdigest()}
    for dep in config["code_dependencies"]:
        path = dep["path"]
        digest = sha256(bounded(root, path).read_bytes()).hexdigest()
        if path in files or digest != dep["sha256"]:
            raise ValueError(f"Source dependency changed: {path}")
        files[path] = digest
    bundle = sha256()
    for path in sorted(files):
        bundle.update(path.encode("utf-8") + b"\0" + bytes.fromhex(files[path]))
    return {"code_sha256": files[entry], "code_bundle_sha256": bundle.hexdigest()}


class StageRun:
    def __init__(self, code, config, bindings=None):
        self.code = Path(code).resolve()
        self.root = self.code.parents[1]
        self.config = config
        if config["run_receipt_protocol_version"] != "2.0.0" or config["solver_backend"] != "python":
            raise ValueError("Use the current Python stage configuration")
        self.run_id = uuid4().hex
        self.start = time.perf_counter()
        self.source = source_identity(self.root, self.code, config)
        self.inputs = capture_roles(config["input_roles"], bindings or role_bindings_cli(config["input_roles"]))
        self.primary = None
        if config["stage"] == "analysis":
            self.primary = bounded(self.root, config["primary_workbook"]).read_bytes()
            if sha256(self.primary).hexdigest() != config["primary_workbook_sha256"]:
                raise ValueError("Accepted primary workbook changed")

    def receipt(self, *, count, reason, solver_version):
        config = self.config
        fields = ("stage", "problem_name", "solver_backend", "solver", "random_seed", "tolerance",
                  "iteration_or_time_limit", "primary_workbook_sha256", "execution_scale_plan_sha256",
                  "primary_quality_spec_sha256", "analysis_comparison_plan_sha256")
        facts = {field: config[field] for field in fields if field in config}
        facts.update(self.source, run_id=self.run_id, run_receipt_version="2.0.0", execution_owner="user",
                     execution_profile="full_fidelity", solver_version=solver_version, actual_stop_reason=reason,
                     repetitions_or_scenarios=count, grid_or_time_range="all declared inputs", fallback_used=False,
                     elapsed_seconds=time.perf_counter()-self.start, platform=platform.platform(),
                     input_members=json.dumps(self.inputs.input_members, ensure_ascii=False), data_sha256=self.inputs.data_sha256)
        if "execution_scale_plan" in config:
            facts["actual_scale_count"] = count
        if self.inputs.auxiliary_data_sha256:
            facts["auxiliary_data_sha256"] = self.inputs.auxiliary_data_sha256
        for flag in ("reduced_data", "coarser_grid", "shorter_horizon", "fewer_repetitions", "relaxed_tolerance", "silent_solver_fallback"):
            facts["allow_" + flag] = False
        return [["项目", "值"], *facts.items()]

    def write(self, tables):
        book = openpyxl.Workbook()
        book.remove(book.active)
        try:
            for name, rows in tables.items():
                sheet = book.create_sheet(name)
                for row in rows:
                    sheet.append(list(row))
            out = BytesIO()
            book.save(out)
        finally:
            book.close()
        self.inputs.verify_current()
        if self.source != source_identity(self.root, self.code, self.config):
            raise ValueError("Source bundle changed during execution")
        if self.primary is not None and bounded(self.root, self.config["primary_workbook"]).read_bytes() != self.primary:
            raise ValueError("Accepted primary workbook changed during execution")
        folder = bounded(self.root, "_candidates") / self.run_id
        folder.mkdir(parents=True, exist_ok=False)
        output = folder / Path(self.config["expected_workbook"]).name
        temporary = folder / "result.tmp"
        try:
            temporary.write_bytes(out.getvalue())
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
        return output
