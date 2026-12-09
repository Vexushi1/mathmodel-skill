"""Current numerical evidence for formal LaTeX writer tests; approvals are synthetic."""
from copy import deepcopy
from pathlib import Path
import shutil
import tempfile

from tests import current_receipt_smoke
from tests.current_receipt_fixture import load_state, promote_stage, run_python_stage, save_state
from tests.claim_fixture import install_record
from tests.test_v900_semantic_identity_binding import SEMANTIC, framework

_SEED = None


def add_sync_metadata(root: Path, state: dict) -> dict:
    """Complete the governance fields of the executed scalar fixture for sync tests."""
    from tests.test_sync_project import capabilities

    assert state["project"]["evidence_format"] == "2.0.0"
    for key, value in {"competition": "DEMO", "problem": "scalar"}.items():
        state["project"].setdefault(key, value)
    for key, value in {
        "requirements": {"total": 0, "completed": [], "pending": []}, "decisions": {},
        "variables": {"locked": [], "source": {}}, "risks": [],
        "next_gate": {"module": "solve_validate", "condition": "Synthetic scalar fixture"},
    }.items():
        state.setdefault(key, value)
    for source in state["data"]["sources"]:
        source.setdefault("role", "raw")
    for field in ("code", "results", "figures", "papers"):
        state.setdefault("artifacts", {}).setdefault(field, [])
    paper = state["paper_framework"]
    for field, value in {
        "path": "模型论文框架.md", "version": "v0.8-project-memory", "mode": "compact",
        "sync_status": "current", "last_sync_scope": "design", "proposition_count": 0,
        "proposition_status": "not_assessed", "propositions": [],
    }.items():
        paper.setdefault(field, value)
    text = (root / "模型论文框架.md").read_text(encoding="utf-8")
    for question, entry in state["subproblems"].items():
        entry.setdefault("classification", {"objective": "explanation", "structures": []})
        entry["capabilities"] = {**capabilities(), **entry.get("capabilities", {})}
        entry.setdefault("framework_section", f"### {question}：第{'一' if question == 'Q1' else '二'}问")
        entry.setdefault("result_summary_status", "current")
        entry.setdefault("result_summary_anchor", entry["framework_section"])
    if "## 当前有效口径" not in text:
        text = ("# 模型论文框架\n\n> 本文件只保留当前有效版本。\n\n"
                "## 当前有效口径\n\n## 各问模型与结果\n\n" + text.removeprefix("# 模型论文框架\n"))
    for heading in ("### Terminology Registry", "### Numeric Profile", "## 图表证据链", "## 待办与缺口"):
        if heading not in text:
            text += "\n" + heading + "\n"
    (root / "模型论文框架.md").write_text(text, encoding="utf-8", newline="\n")
    paper.pop("sha256", None)
    return state


def scalar_identity(question="Q1", *, input_source="model.json", preprocessing="not_needed"):
    return {
        "schema_version": "1.0.0", "question": question,
        "research_object": "Synthetic scalar equation a*x=b",
        "data_scope": [{"id": "D1", "source": input_source, "role": "finite scalar coefficients"}],
        "variables": [{"id": "V1", "symbol": "x", "role": "state", "unit": "1", "domain": "real"}],
        "parameters": [{"id": "P1", "symbol": "a", "unit": "1"}, {"id": "P2", "symbol": "b", "unit": "1"}],
        "assumptions": [{"id": "A1", "statement": "finite coefficients with a nonzero"}],
        "objective": {"sense": "solve", "expression": "a*x=b"},
        "constraints": [{"id": "C1", "expression": "a != 0"}],
        "preprocessing_decision": preprocessing,
        "algorithm_semantics": {"model_family": "scalar_linear_equation", "solver_role": "direct_division"},
        "dependencies": [],
    }


def scalar_framework(identity):
    text = framework(identity)
    question = identity["question"]
    if question != "Q1":
        text = text.replace("### Q1：第一问", "### Q2：第二问")
        for marker in ("BEGIN", "END"):
            text = text.replace(f"HSK_SEMANTIC_IDENTITY_{marker} Q1", f"HSK_SEMANTIC_IDENTITY_{marker} {question}")
    return text


def scalar_approval(identity):
    """Maintenance-only approved model record, bound to this exact scalar identity."""
    question = identity["question"]
    text = scalar_framework(identity)
    inspected = SEMANTIC.inspect_question_semantics(SEMANTIC.question_sections(text)[question], question)
    digest = SEMANTIC.semantic_identity_hash(identity)
    return {
        "model_challenge_status": "passed", "human_model_approval_status": "approved",
        "semantic_revision": 3, "approved_semantic_revision": 3,
        "semantic_identity_schema_version": "1.0.0", "semantic_identity_hash": digest,
        "validated_semantic_identity_hash": digest, "approved_semantic_identity_hash": digest,
        "semantic_text_hash": inspected["semantic_text_hash"],
    }


def _seed():
    global _SEED
    if _SEED is not None:
        return Path(_SEED.name).resolve()
    temporary = tempfile.TemporaryDirectory(prefix="current-paper-evidence-")
    root = Path(temporary.name).resolve()
    current_receipt_smoke.prepare(root, "python")
    state = load_state(root)
    sib = scalar_identity()
    state["subproblems"]["Q1"].update(scalar_approval(sib))
    (root / "模型论文框架.md").write_text(scalar_framework(sib), encoding="utf-8")
    save_state(root, state)
    code = root / "问题一求解/问题一求解.py"
    candidate = run_python_stage(root, code, {"model": "model.json"})
    issues, _, _ = promote_stage(root, candidate)
    if issues:
        raise AssertionError(issues)
    _SEED = temporary
    return root


def prepare_current_paper(root: Path, main: Path) -> dict:
    """Retain the test manuscript and add a real scalar result to its formal chain."""
    root, main = Path(root).resolve(), Path(main).resolve()
    seed = _seed()
    for source in seed.iterdir():
        if source.name == "_candidates":
            continue
        target = root / source.name
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        else:
            shutil.copyfile(source, target)
    return bind_current_paper(root, main)


def bind_current_paper(root: Path, main: Path, *, value="3") -> dict:
    """Bind the accepted scalar result of an already prepared current project."""
    root, main = Path(root).resolve(), Path(main).resolve()
    state = deepcopy(load_state(root))
    install_record(state)
    paper = state["paper_framework"]
    paper["claim_evidence"]["claims"][0].update(
        text=f"Synthetic scalar result is {value}.", numeric_profile_id="N99")
    paper["claim_evidence"]["claims"][0]["assertion"].update(value=value, unit="1", display_location="body")
    paper["numeric_profile"][0].update(unit="1", abstract_decimals=0, body_decimals=0)
    evidence_path = main.parent / "current_evidence.tex"
    relative = evidence_path.relative_to(root).as_posix()
    paper["paper_fragments"] = [
        {"id": "paper.abstract.q1", "kind": "abstract_claim", "scope": "Q1", "depends_on": ["claim:answer_claim"],
         "anchor": "Current abstract result:", "source_file": relative, "status": "current"},
        {"id": "paper.result.q1", "kind": "question_result_text", "scope": "Q1", "depends_on": ["claim:answer_claim"],
         "anchor": "Current body result:", "source_file": relative, "status": "current"},
    ]
    paper["claim_consumption_policy"] = {
        "protocol_version": "2.0.0", "paper_source": {"format": "latex", "entrypoint": main.relative_to(root).as_posix()},
        "required_consumptions": [{"claim_id": "answer_claim", "fragment_kinds": ["abstract_claim", "question_result_text"]}],
        "figure_bindings": [],
    }
    evidence_path.write_text(f"Current abstract result: {value}.\n\nCurrent body result: {value}.\n", encoding="utf-8", newline="\n")
    text = main.read_text(encoding="utf-8")
    main.write_text(text.replace("\\end{document}", "\n\\input{current_evidence}\n\\end{document}", 1),
                    encoding="utf-8", newline="\n")
    framework_path = root / "模型论文框架.md"
    original = framework_path.read_text(encoding="utf-8")
    rows = ["### Paper Fragment Dependency Map", "",
            "| Fragment ID | 类型 | 范围 | 依赖对象 | 正文/摘要锚点 | LaTeX 源码文件（可选） | 状态 |",
            "|---|---|---|---|---|---|---|"]
    for fragment in paper["paper_fragments"]:
        rows.append("| " + " | ".join((fragment["id"], fragment["kind"], "Q1", "claim:answer_claim",
                    fragment["anchor"], f"`{relative}`", "current")) + " |")
    framework_path.write_text(original.split("### Paper Fragment Dependency Map", 1)[0] + "\n" + "\n".join(rows) + "\n",
                              encoding="utf-8", newline="\n")
    paper.pop("sha256", None)
    save_state(root, state)
    return state


def attest_current_paper(root: Path, main: Path) -> dict:
    """Create the actual current formal audit used by compile evidence fixtures."""
    from audit_latex_project import audit_project, write_audit_report

    root, main = Path(root).resolve(), Path(main).resolve()
    prepare_current_paper(root, main)
    framework_path = root / "模型论文框架.md"
    findings = audit_project(main, framework_path=framework_path, require_framework=True, formal=True)
    report = write_audit_report(main_file=main, findings=findings, framework_path=framework_path)
    if report["status"] != "passed":
        raise AssertionError(report)
    return report
