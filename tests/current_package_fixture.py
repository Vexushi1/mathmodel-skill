"""Current package fixtures with executed stages and synthetic Figure/TeX proof inputs."""
from copy import deepcopy
from pathlib import Path
import shutil
import tempfile

import openpyxl

from tests.current_paper_fixture import bind_current_paper, scalar_approval, scalar_framework, scalar_identity
from tests.current_receipt_fixture import (
    deliver_stage, file_hash, instantiate_stage, load_state, promote_stage, run_python_stage, save_state,
)
from tests.test_solver_backend_preprocessing import MODEL_ROLE
import artifact_fingerprint
import audit_latex_project
import claim_consumption
import latex_delivery

ROOT = Path(__file__).resolve().parents[1]
_SEEDS = {}


def _run(root, code, bindings):
    deliver_stage(root, code)
    candidate = run_python_stage(root, code, bindings)
    issues, official, state = promote_stage(root, candidate)
    if issues:
        raise AssertionError(issues)
    return official, state


def _dependent_source(source, stage):
    read = ("    upstream = run.inputs.values['upstream']\n"
            "    upstream_value, = upstream.loc[upstream['指标'] == '解', '数值']\n")
    if stage == "primary":
        marker = "    residual = abs(coefficient * solution - rhs)\n"
        replacement = marker + read + "    residual = max(residual, abs(solution - upstream_value))\n"
    else:
        marker = "    baseline = number(matches[0])\n"
        replacement = (marker + read + "    if abs(baseline - upstream_value) > config['tolerance']:\n"
                       "        raise ValueError('The baseline must match the accepted upstream solution')\n")
    assert source.count(marker) == 1
    return source.replace(marker, replacement).replace("根据原系数与返回解逆算", "核对方程残差与已验上游解一致性")


def _numerical_project(root, *, analysis, preprocessing, questions, preprocessing_workbook, raw_auxiliary,
                       result_dependency):
    source = "附件/附件1.xlsx"
    raw = root / source
    raw.parent.mkdir(parents=True)
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "模型输入"
    sheet.append(["coefficient", "right_hand_side", "sensitivity_coefficients"])
    sheet.append([2, 6, "[1.5,2,3]"])
    book.save(raw)
    book.close()
    state = {
        "project": {"evidence_format": "2.0.0", "competition": "DEMO", "current_phase": "solve_validate"},
        "execution": {"solver_backend": "python", "solver_backend_selection_reason": "Synthetic scalar package fixture"},
        "data": {"active_source_mode": "raw", "sources": [{"name": "samples" if preprocessing else "model", "path": source}]},
        "preprocessing": {"decision": "project_level" if preprocessing else "not_needed",
                          "status": "pending" if preprocessing else "not_applicable",
                          "quality_status": "pending" if preprocessing else "not_applicable"},
        "subproblems": {},
    }
    input_path = preprocessing_workbook if preprocessing else source
    identities = [scalar_identity(f"Q{n}", input_source=input_path,
                  preprocessing="project_level" if preprocessing else "not_needed") for n in range(1, questions + 1)]
    if result_dependency:
        assert questions == 2 and not preprocessing
        identity = identities[1]
        identity["dependencies"] = [{"question": "Q1", "kind": "result", "selector": "核心指标/解"}]
        identity["data_scope"].append({"id": "D2", "source": "问题一求解/问题一求解结果.xlsx",
                                       "role": "accepted upstream baseline solution"})
        identity["parameters"].append({"id": "P3", "symbol": "upstream_Q1", "unit": "1"})
        identity["constraints"].append({"id": "C2", "expression": "x at baseline a = upstream_Q1"})
    if preprocessing:
        state["preprocessing"]["covered_raw_sources"] = [source]
    if raw_auxiliary:
        auxiliary = root / raw_auxiliary
        auxiliary.parent.mkdir(parents=True, exist_ok=True)
        auxiliary.write_text('{"right_hand_side_offset":0}', encoding="utf-8")
        state["data"]["sources"].append({"name": "constraints", "path": raw_auxiliary})
        for identity in identities:
            identity["data_scope"].append({"id": "D2", "source": raw_auxiliary, "role": "zero right-hand-side offset"})
            identity["parameters"].append({"id": "P3", "symbol": "c", "unit": "1"})
            identity["constraints"].append({"id": "C2", "expression": "c = 0"})
            identity["objective"]["expression"] = "a*x=b+c"
    for identity in identities:
        state["subproblems"][identity["question"]] = {
            "status": "designed", "selected_model": "a*x=b", "capabilities": {},
            "depends_on": [{"question": item["question"], "kind": item["kind"]}
                           for item in identity["dependencies"]],
            **scalar_approval(identity),
        }
    sections = [scalar_framework(item) for item in identities]
    text = sections[0] + "\n" + "\n".join(item.removeprefix("# 模型论文框架\n") for item in sections[1:])
    (root / "模型论文框架.md").write_text(text, encoding="utf-8")
    save_state(root, state)
    raw_role = dict(deepcopy(MODEL_ROLE), kind="raw", distributable=True)
    if preprocessing:
        code, _, _ = instantiate_stage(root, ROOT / "tests/fixtures/solver_backends/python_preprocessing.py",
            "数据预处理/数据预处理.py", updates={"input_roles": [dict(raw_role, role="samples")]})
        official, state = _run(root, code, {"samples": source})
        if official.relative_to(root).as_posix() != preprocessing_workbook:
            # Keep the original accepted bytes; the reader supports an explicitly registered copy.
            shutil.copyfile(official, root / preprocessing_workbook)
            state["preprocessing"]["workbook"] = preprocessing_workbook
            save_state(root, state)
        (root / "数据预处理/data_process.m").write_text(
            "% Synthetic plotting source fixture; native rendering is not asserted.\n", encoding="utf-8")
    role = deepcopy(MODEL_ROLE) if preprocessing else raw_role
    roles, bindings = [role], {"model": input_path}
    if raw_auxiliary:
        roles.append({"role": "constraints", "kind": "raw", "format": "bytes", "distributable": True})
        bindings["constraints"] = raw_auxiliary
    for n, chinese in enumerate(("一", "二")[:questions], 1):
        problem, question = f"问题{chinese}", f"Q{n}"
        directory = problem + "求解"
        primary_relative = f"{directory}/{problem}求解结果.xlsx"
        stage_roles, stage_bindings = deepcopy(roles), dict(bindings)
        if result_dependency and n == 2:
            upstream = "问题一求解/问题一求解结果.xlsx"
            state["data"]["sources"].append({"name": "upstream", "path": upstream, "role": "accepted result"})
            save_state(root, state)
            stage_roles.append({"role": "upstream", "kind": "raw", "format": "xlsx", "sheet": "核心指标",
                                "fields": [{"name": "指标", "type": "text", "unit": "1"},
                                           {"name": "数值", "type": "number", "unit": "1"}],
                                "keys": ["指标"], "distributable": True})
            stage_bindings["upstream"] = upstream
        updates = {"problem_name": problem, "expected_workbook": primary_relative, "input_roles": stage_roles}
        code, _, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_solver.py",
                                       f"{directory}/{problem}求解.py", updates=updates)
        source_text = code.read_text(encoding="utf-8").replace("Q1", question)
        if result_dependency and n == 2:
            source_text = _dependent_source(source_text, "primary")
        code.write_text(source_text, encoding="utf-8", newline="\n")
        primary, state = _run(root, code, stage_bindings)
        entry = state["subproblems"][question]
        if analysis == "passed":
            entry.update(result_analysis_requirement_reason="Check the supplied coefficient scenarios",
                         analysis_methods=["参数敏感性"])
            save_state(root, state)
            updates.update(expected_workbook=f"{directory}/{problem}结果深化分析.xlsx",
                           primary_workbook=primary_relative, primary_workbook_sha256=file_hash(primary))
            code, _, _ = instantiate_stage(root, ROOT / "templates/code/current/q1_analysis.py",
                                           f"{directory}/{problem}结果深化分析.py", updates=updates)
            source_text = code.read_text(encoding="utf-8").replace("Q1", question)
            if result_dependency and n == 2:
                source_text = _dependent_source(source_text, "analysis")
            code.write_text(source_text, encoding="utf-8", newline="\n")
            _, state = _run(root, code, stage_bindings)
        else:
            entry.update(result_analysis_status="not_required",
                         result_analysis_requirement_reason="This fixture reports the exact supplied scalar equation")
            save_state(root, state)


def attach_package_paper(root, questions, *, value="3"):
    root = Path(root).resolve()
    main = root / "final_latex/main.tex"
    main.parent.mkdir()
    main.write_text("\\documentclass{article}\n\\usepackage{graphicx}\n\\begin{document}\n"
                    "Synthetic scalar results.\n\\end{document}\n", encoding="utf-8", newline="\n")
    state = bind_current_paper(root, main, value=value)
    state["plotting"] = {"backend": "matlab", "selection_reason": "Synthetic package Figure source"}
    paper = state["paper_framework"]
    record, policy = paper["claim_evidence"], paper["claim_consumption_policy"]
    paper["numeric_profile"][0].update(unit="无量纲", figure_caption_decimals=0)
    record["claims"][0]["assertion"]["unit"] = "无量纲"
    state["artifacts"] = {"compiled_pdf": "final_latex/main.pdf", "latex_source": "final_latex/main.tex",
                          "compile_report": "final_latex/compile_report.yaml", "figures": [], "approved_figures": []}
    if state["preprocessing"]["decision"] == "project_level":
        relative = "数据预处理/input_audit.png"
        (root / relative).write_bytes(b"\x89PNG\r\n\x1a\nsynthetic input audit figure")
        state["artifacts"]["figures"].append(relative)
        state["artifacts"]["approved_figures"].append(relative)
    rows = []
    for n, chinese in enumerate(("一", "二")[:questions], 1):
        question = f"Q{n}"
        source_id = "answer" if n == 1 else f"answer_q{n}"
        claim_id = "answer_claim" if n == 1 else f"answer_claim_q{n}"
        if n != 1:
            source = deepcopy(record["sources"][0])
            source.update(id=source_id, question=question)
            record["sources"].append(source)
            claim = deepcopy(record["claims"][0])
            claim.update(id=claim_id, scope=question)
            claim["evidence"][0]["ref"] = f"source:{source_id}"
            claim["assertion"]["evidence_ref"] = f"source:{source_id}"
            record["claims"].append(claim)
            with (main.parent / "current_evidence.tex").open("a", encoding="utf-8") as output:
                output.write(f"\nOther abstract result: {value}.\n\nOther body result: {value}.\n")
            for kind, label in (("abstract_claim", "abstract"), ("question_result_text", "body")):
                paper["paper_fragments"].append({"id": f"paper.{label}.q{n}", "kind": kind, "scope": question,
                    "depends_on": [f"claim:{claim_id}"], "anchor": f"Other {label} result:",
                    "source_file": "final_latex/current_evidence.tex", "status": "current"})
            policy["required_consumptions"].append({"claim_id": claim_id,
                "fragment_kinds": ["abstract_claim", "question_result_text"]})
        policy["required_consumptions"][n - 1]["fragment_kinds"].append("figure_or_table_claim")
        image_relative = f"figures/q{n}_f01.png"
        image = root / image_relative
        image.parent.mkdir(exist_ok=True)
        image.write_bytes(b"\x89PNG\r\n\x1a\nsynthetic Figure identity fixture")
        script_relative = f"问题{chinese}求解/q{n}_plot.m"
        script = root / script_relative
        script.write_text(f"function q{n}_plot\nT = readtable('问题{chinese}求解结果.xlsx');\n"
                          f"exportgraphics(gcf, '../{image_relative}');\nend\n", encoding="utf-8", newline="\n")
        entry = state["subproblems"][question]
        entry["matlab_script"] = script_relative
        for field in ("artifact_hashes", "validated_artifact_hashes"):
            entry[field].update(matlab_script=file_hash(script),
                                figure_bundle=artifact_fingerprint.combined_hash([image], root))
        entry.update(artifacts_stale=False, stale_layers=[])
        state["artifacts"]["figures"].append(image_relative)
        state["artifacts"]["approved_figures"].append(image_relative)
        fragment_id, figure_id = f"paper.figure.q{n}", f"Q{n}_F01"
        source_file = f"final_latex/figure_q{n}.tex"
        caption = f"Scalar result {value} 无量纲."
        (root / source_file).write_text(
            "\\begin{figure}\n\\centering\n" + f"\\includegraphics{{../{image_relative}}}\n"
            + f"\\caption{{{caption}}}\n\\label{{fig:q{n}-f01}}\n"
            + f"\\end{{figure}}\nSee Figure~\\ref{{fig:q{n}-f01}}.\n", encoding="utf-8", newline="\n")
        text = main.read_text(encoding="utf-8")
        main.write_text(text.replace("\\end{document}", f"\\input{{figure_q{n}}}\n\\end{{document}}"), encoding="utf-8", newline="\n")
        paper["paper_fragments"].append({"id": fragment_id, "kind": "figure_or_table_claim", "scope": question,
            "depends_on": [f"claim:{claim_id}"], "anchor": "Scalar result", "source_file": source_file, "status": "current"})
        policy["figure_bindings"].append({"figure_id": figure_id, "fragment_id": fragment_id,
            "carrier_locator": {"kind": "latex_label", "value": f"fig:q{n}-f01"}, "image_path": image_relative,
            "source_bindings": [{"source_id": source_id, "sheet": "核心指标", "required_headers": ["数值"]}]})
        rows.append(f"| {figure_id} | {caption} | result figure | {entry['solution_workbook']} | 核心指标/数值 | "
                    f"{script_relative} | {image_relative} | scalar result | {source_file}:7 |")
    framework = root / "模型论文框架.md"
    text = framework.read_text(encoding="utf-8").split("### Paper Fragment Dependency Map", 1)[0]
    text += "### Paper Fragment Dependency Map\n\n| Fragment ID | 类型 | 范围 | 依赖对象 | 正文/摘要锚点 | LaTeX 源码文件（可选） | 状态 |\n|---|---|---|---|---|---|---|\n"
    for fragment in paper["paper_fragments"]:
        text += "| " + " | ".join((fragment["id"], fragment["kind"], fragment["scope"],
            ";".join(fragment["depends_on"]), fragment["anchor"], f"`{fragment['source_file']}`", "current")) + " |\n"
    text += ("\n## 图表证据链\n\n| 图号 | DOCX/LaTeX 图注 | 图型/作用 | 源工作簿 | 工作表/精确唯一表头 | 绘图程序 | 导出文件 | 正文支撑判断 | 正文引用位置 |\n"
             "|---|---|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n")
    framework.write_text(text, encoding="utf-8", newline="\n")
    save_state(root, state)
    return state


def compile_fixture(root, state):
    root = Path(root).resolve()
    """Persist real audit/compile reports from explicit synthetic TeX inputs."""
    state["artifacts"]["compile_report"] = "final_latex/compile_report.yaml"
    save_state(root, state)
    final = root / "final_latex"
    main = final / "main.tex"
    text = main.read_text(encoding="utf-8")
    if "\\usepackage{fixture_inputs}" not in text:
        main.write_text(text.replace("\\begin{document}", "\\usepackage{fixture_inputs}\n\\begin{document}"),
                        encoding="utf-8", newline="\n")
    (final / "fixture_inputs.sty").write_text("\\input{values.cfg}\n", encoding="utf-8", newline="\n")
    (final / "values.cfg").write_text("% synthetic compile dependency\n", encoding="utf-8", newline="\n")
    if not (final / "main.pdf").is_file():
        (final / "main.pdf").write_bytes(b"%PDF-synthetic-package-proof-fixture")
    (final / "main.log").write_text("This is XeTeX\n", encoding="utf-8", newline="\n")
    for name in ("unused.fls", "unused.log"):
        (final / name).write_bytes(name.encode())
    gate = claim_consumption.formal_paper_gate(root)
    if gate["status"] != "passed":
        raise AssertionError(gate["issues"])
    audit = audit_latex_project.write_audit_report(main_file=main, findings=[], framework_path=root / "模型论文框架.md")
    if audit["status"] != "passed":
        raise AssertionError(audit)
    options = {"project_root": root, "allowed_external_graphics": {
        row["image_token"]: root / row["image_path"] for row in gate["figure_graphic_bindings"]}}
    paths = latex_delivery.source_bundle_files(main, **options)
    tokens = [path.relative_to(final).as_posix() if path.is_relative_to(final)
              else "../" + path.relative_to(root).as_posix() for path in paths]
    # Relative recorder inputs deliberately survive copying the completed unit fixture.
    (final / "main.fls").write_text("".join(f"INPUT {token}\n" for token in tokens), encoding="utf-8", newline="\n")
    profile = latex_delivery.current_profile_config("cumcm")
    report = latex_delivery.write_compile_report(project=final, main=main, profile="cumcm", engine="xelatex",
        bibliography=profile["bibliography"], sequence=profile["sequence"], profile_config=profile)
    if report["status"] != "passed":
        raise AssertionError(report)
    return final / "compile_report.yaml", report


def complete_project(root, *, analysis="not_required", preprocessing=False, questions=2,
                     preprocessing_workbook="数据预处理/数据预处理结果.xlsx", raw_auxiliary=None,
                     result_dependency=False):
    root = Path(root).resolve()
    key = (analysis, preprocessing, questions, preprocessing_workbook, raw_auxiliary, result_dependency)
    if key not in _SEEDS:
        temporary = tempfile.TemporaryDirectory(prefix="current-package-")
        seed = Path(temporary.name).resolve()
        try:
            _numerical_project(seed, analysis=analysis, preprocessing=preprocessing, questions=questions,
                               preprocessing_workbook=preprocessing_workbook, raw_auxiliary=raw_auxiliary,
                               result_dependency=result_dependency)
            state = attach_package_paper(seed, questions)
            compile_fixture(seed, state)
        except BaseException:
            temporary.cleanup()
            raise
        _SEEDS[key] = temporary
    shutil.copytree(_SEEDS[key].name, root, dirs_exist_ok=True, ignore=shutil.ignore_patterns("_candidates"))
    return load_state(root)
