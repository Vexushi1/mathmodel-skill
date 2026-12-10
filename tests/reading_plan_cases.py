"""Synthetic reading cases backed by executed binary-cost workbooks."""
from __future__ import annotations

import hashlib
import importlib.util
import sys
import shutil
import tempfile
from pathlib import Path

import yaml

CASES = (
    ("facts_current", "framework_sync", "仅同步已验收结果摘要，不修改模型。", "current"),
    ("facts_unscoped", "framework_sync", "仅同步已验收结果摘要，不修改模型。", None),
    ("facts_model_change", "framework_sync", "修改物性公式和假设并同步结果摘要。", "current"),
    ("facts_ambiguous", "framework_sync", "更新框架。", "current"),
    ("facts_stale_framework", "framework_sync", "仅同步已验收结果摘要，不修改模型。", "stale_framework"),
    ("facts_hash_drift", "framework_sync", "仅同步已验收结果摘要，不修改模型。", "data_drift"),
    ("facts_identity_drift", "framework_sync", "仅同步已验收结果摘要，不修改模型。", "identity_drift"),
    ("facts_stale_dependency", "framework_sync", "仅同步已验收结果摘要，不修改模型。", "stale_dependency"),
    ("new_field", "figures", "为时空含水率设计结果图。", None),
    ("style_current", "figures", "只改现有图的配色与线宽，保持数据和坐标口径不变。", "current"),
    ("style_unscoped", "figures", "只改配色和线宽。", None),
    ("style_data_change", "figures", "只改配色，同时对数据平滑。", "current"),
    ("style_figure_drift", "figures", "只改配色和线宽。", "figure_drift"),
    ("style_no_approval", "figures", "只改配色和线宽。", "no_figure_approval"),
    ("mechanism", "editable_mechanism_diagram", "绘制可编辑机理图。", None),
    ("project_sync", "project_sync", "检查产物一致性。", None),
    ("receipt", "returned_workbook_validation", "验收返回工作簿。", None),
    ("mixed", ["figures", "framework_sync"], "绘图并修改框架。", "current"),
    ("cumcm_writing", "latex", "修改摘要措辞。", None),
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bind_current_solver_project(root: Path, state: dict, repo: Path | None = None) -> None:
    helper = _load_fixture(Path(__file__).with_name("reading_numeric_fixture.py"), "reading_numerical_adapter")
    saved = helper.bind_binary_project(repo or Path(__file__).resolve().parents[1], root, state)
    state.clear()
    state.update(saved)


def _load_fixture(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Existing fixture is unavailable: {path}")
    helper = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = helper
    spec.loader.exec_module(helper)
    return helper


_SEEDS = {}


def _accepted_seed(repo):
    key = str(repo.resolve())
    if key in _SEEDS:
        return Path(_SEEDS[key].name)
    temporary = tempfile.TemporaryDirectory(prefix="accepted-reading-seed-")
    root = Path(temporary.name).resolve()
    helper = _load_fixture(repo / "tests/optimization_baseline.py", "p2_existing_fixture")
    helper.build_project(repo, root, "approved")
    framework = root / "模型论文框架.md"
    text = framework.read_text(encoding="utf-8")
    text = text.replace("### Q1", "## 当前有效口径\n已锁定的测试模型。\n\n## 各问模型与结果\n\n### Q1", 1)
    text += "\n## 图表证据链\n登记图与工作簿对应关系。\n\n## 待办与缺口\n当前测试无待办。\n"
    framework.write_text(text, encoding="utf-8", newline="\n")
    state = yaml.safe_load((root / "state/project_state.yaml").read_bytes())
    bind_current_solver_project(root, state, repo)
    _SEEDS[key] = temporary
    return root


def build_project(repo: Path, root: Path, mode: str) -> None:
    seed = _accepted_seed(repo)
    shutil.copytree(seed, root, dirs_exist_ok=True)
    state_path = root / "state/project_state.yaml"
    state = yaml.safe_load(state_path.read_bytes())
    framework = root / "模型论文框架.md"
    text = framework.read_text(encoding="utf-8")
    text = text.replace("待求解。", "已枚举全部四个二元决策。最小成本为 -2 CNY，决策为 (0,1)；所测三种正比例成本扰动均保持该决策。")
    framework.write_text(text, encoding="utf-8", newline="\n")
    q = state["subproblems"]["Q1"]
    if mode in {"stale_dependency", "identity_drift"}:
        binding = _load_fixture(repo / "tests/test_v900_semantic_identity_binding.py", "p2_dependency_binding")
        section = binding.SEMANTIC.question_sections(text)["Q1"]
        payload = binding.SEMANTIC.inspect_question_semantics(section, "Q1")["identity"]
        old_payload = yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
        if mode == "stale_dependency":
            edge = {"question": "Q2", "kind": "result"}
            payload["dependencies"] = [edge]
            q.update(binding.structured_question(payload), depends_on=[{**edge, "note": "test dependency"}])
            state["subproblems"]["Q2"] = {"artifacts_stale": True}
        else:
            payload["objective"]["sense"] = "maximize"
        text = text.replace(old_payload, yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), 1)
        framework.write_text(text, encoding="utf-8", newline="\n")
    folder = root / "问题一求解"
    state["plotting"] = {"backend": "matlab", "selection_reason": "全题数值图采用 MATLAB"}
    script = folder / "q1_plot.m"
    script.write_text("% synthetic rendering source, never executed\n", encoding="utf-8")
    figure = folder / "test.svg"
    figure.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>', encoding="utf-8")
    from artifact_fingerprint import combined_hash
    q["matlab_script"] = script.relative_to(root).as_posix()
    from artifact_fingerprint import framework_section_hash
    observed = dict(matlab_script=digest(script), figure_bundle=combined_hash([figure], root),
                    framework=framework_section_hash(framework, "### Q1：第一问"))
    for field in ("artifact_hashes", "validated_artifact_hashes"):
        q[field].update(observed)
    q["stale_layers"] = [layer for layer in q.get("stale_layers", []) if layer not in observed]
    q["artifacts_stale"] = bool(q["stale_layers"])
    state["artifacts"] = {"approved_figures": [figure.relative_to(root).as_posix()]}
    from validate_model_paper_framework import sha256_text
    state["paper_framework"] = {"sync_status": "current", "sha256": sha256_text(text)}
    if state.get("project", {}).get("evidence_format") == "2.0.0":
        # Register the intended carrier and the executed binary-model result.
        # Reading this plan does not qualify an unwritten manuscript.
        state["paper_framework"].update({
            "claim_consumption_policy": {
                "protocol_version": "2.0.0",
                "paper_source": {"format": "latex", "entrypoint": "final_latex/main.tex"},
                "required_consumptions": [{"claim_id": "minimum_cost",
                    "fragment_kinds": ["abstract_claim", "question_result_text"]}],
                "figure_bindings": [],
            },
            "claim_evidence": {
                "protocol_version": "1.0.0",
                "sources": [{"id": "objective", "question": "Q1", "stage": "primary",
                    "artifact_role": "solution_workbook", "selector": {
                        "sheet": "核心指标", "header_row": 1, "row_key": {"指标": "目标函数值"},
                        "expected_cardinality": 1, "value_type": "scalar", "value_column": "数值",
                        "identity_columns": {"metric": "指标"}, "unit": {"kind": "column", "column": "单位"}}}],
                "derivations": [],
                "claims": [{"id": "minimum_cost", "scope": "Q1", "kind": "computational",
                    "text": "The minimum cost over all binary decisions is -2 CNY.",
                    "evidence": [{"ref": "source:objective", "relation": "supports"}],
                    "assertion": {"evidence_ref": "source:objective", "value": "-2", "unit": "CNY"}}],
            },
        })
    if mode == "stale_framework":
        state["paper_framework"]["sync_status"] = "stale"
    elif mode == "data_drift":
        (root / q["solution_workbook"]).write_bytes(b"different input after acceptance")
    elif mode == "figure_drift":
        figure.write_text("changed after visual approval", encoding="utf-8")
    elif mode == "no_figure_approval":
        state["artifacts"]["approved_figures"] = []
    elif mode not in {"current", "identity_drift", "stale_dependency"}:
        raise ValueError(f"Unknown reading fixture: {mode}")
    state_path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8", newline="\n")


def build_presentation_project(repo: Path, root: Path, variant: str) -> dict:
    from reading_presentation_cases import build

    binding = _load_fixture(repo / "tests/test_v900_semantic_identity_binding.py", "presentation_semantic_binding")
    return build(repo, root, variant, binding)


def observe_presentation_materials(root: Path, metadata: dict) -> dict:
    from reading_presentation_cases import observe

    return observe(root, metadata)
