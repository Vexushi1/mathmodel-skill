"""Three CUMCM writing cases with current paper text, solver source and numerical evidence."""
from __future__ import annotations

import ast
import hashlib
import json
from io import BytesIO
from pathlib import Path

import yaml


PATHS = {
    "state": "state/project_state.yaml", "framework": "模型论文框架.md",
    "body": "final_latex/sections/06_question1.tex", "entrypoint": "final_latex/main.tex", "input": "input.json",
    "code": "问题一求解/问题一求解.py", "workbook": "问题一求解/问题一求解结果.xlsx",
}
ENTRYPOINT = r"""\documentclass{ctexart}
\usepackage{amsmath,amssymb,amsthm}
\newenvironment{hskproposition}[1]{\paragraph{#1}}{}
\newenvironment{hskproof}{\begin{proof}}{\end{proof}}
\begin{document}
\input{sections/06_question1}
\end{document}
"""
REQUESTS = {
    "proof": "只调整第一问已有命题 P1 证明的分页和公式编号。",
    "stepwise": "只统一第一问已有分步算法 A1 的步骤编号和段间距。",
    "pseudocode": "只调整第一问已有伪代码 A1 的缩进和行号。",
}
FORMULA_HEADER = (
    "#### 核心公式 Trace\n\n"
    "| Formula ID | 对应小问 | Role | Source | Depends on | Derivation | Destination | 代码/证据锚点 | 状态 |\n"
    "|---|---|---|---|---|---|---|---|---|\n"
)
PROOF_PACK = "packs/artifact/proposition_proof.md"
ALGORITHM_PACK = "packs/artifact/algorithm_flow.md"
SUMMARY_SOURCE = "core/writing_reasoning_contract.yaml#adaptive_core_model_summary"
LATEX_SOURCE = "modules/05_writing/latex.md#5-图表命题和算法环境"
PROPOSITION = {
    "id": "P1", "title": "线性递推的唯一稳态与全局收敛", "related_question": "Q1",
    "claim_type": "stability_or_error_bound", "proof_level": "full", "status": "current",
    "assumptions_and_domain": "实数初值与常数 b，0<a<2", "conclusion": "唯一稳态为 b/a，任意初值均收敛到它",
    "modeling_effect": "长期水平由 ax=b 直接求解", "failure_boundary": "a=2 时非稳态初值产生二周期",
    "framework_anchor": "P1",
}
BODY = {
    "proof": r"""\subsection{长期稳态}\label{sec:q1}
\begin{hskproposition}{线性递推的唯一稳态与全局收敛}\label{prop:q1-stability}
给定 $x_0,b\in\mathbb R$、$0<a<2$，递推 $x_{k+1}=(1-a)x_k+b$ 有唯一稳态，
且任意初值的轨道收敛到该稳态。
\end{hskproposition}
\begin{hskproof}
稳态满足 $a x^*=b$。由 $a>0$ 得 $x^*=b/a$，代入原式即知它存在且唯一。
置 $e_k=x_k-x^*$，两式相减得 $e_{k+1}=(1-a)e_k$。从 $k=0$ 归纳，
\begin{equation}e_k=(1-a)^k e_0.\label{eq:p1-error}\end{equation}
由式~\eqref{eq:p1-error} 与 $|1-a|<1$ 知 $e_k\to0$。当 $a=2$ 且 $e_0\ne0$ 时误差正负交替，不收敛。
\end{hskproof}
据命题~\ref{prop:q1-stability}，长期水平可用 $ax=b$ 计算。给定 $a=0.5,b=2,x_0=1$，稳态为 4，原方程绝对残差为 0。
""",
    "stepwise": r"""\subsection{双站采样汇总}\label{sec:q1}
算法 A1 使用两站在 $0,2,4,6$ 秒的同步观测，阈值为 8，观测量无量纲。
\begin{enumerate}
\item 对每站求峰值 $p_i=\max_t c_{it}$，保留所有满足 $c_{it}=p_i$ 的采样时刻。
\item 在各站按时刻顺序取首个 $c_{it}\ge8$ 的采样点。未达阈值的站记录未触发、空时刻及原因。
\item 对每个时刻先跨站求和，再取最大值。处理完四个采样点停止，末采样时刻为 6 秒。
\end{enumerate}
A 站峰值 9（2、6 秒），B 站峰值 7（2、4 秒）。A 站在 2 秒触发，B 站全部采样值低于阈值，全网同步峰值为 16。
""",
    "pseudocode": r"""\subsection{双站采样汇总}\label{sec:q1}
算法 A1 输入按时间排列的两站无量纲观测、秒时刻 $T=(0,2,4,6)$ 和阈值 8。
\begin{enumerate}
\item 对每站 $i$：
\item \hspace*{1em} $p_i\gets\max_t c_{it}$，建立空峰时表和空事件时刻表。
\item \hspace*{1em} 按时刻遍历四个采样点：
\item \hspace*{2em} 若 $c_{it}=p_i$，追加当前时刻到峰时表。
\item \hspace*{2em} 若 $c_{it}\ge8$，追加当前时刻到事件时刻表。
\item \hspace*{1em} 输出峰值和全部峰时。若事件表非空，取首个事件时刻，否则记录未触发、空时刻及原因。
\item 跨站按时刻求和，输出 $\max_t\sum_i c_{it}$，记录样本数 4 和末时刻 6 秒后停止。
\end{enumerate}
A 站峰值 9（2、6 秒），B 站峰值 7（2、4 秒）。A 站在 2 秒触发，B 站全部采样值低于阈值，全网同步峰值为 16。
""",
}


def _sheets(proof):
    if proof:
        return {
            "运行配置": [("项目", "值"), ("fixture", "固定输入与预期结果"), ("stage", "primary"),
                     ("solver", "direct"), ("tolerance", 1e-8), ("iteration_or_time_limit", "direct")],
            "核心指标": [("指标", "数值"), ("解", 4), ("绝对方程残差", 0)],
            "数据审计": [("等级", "检查项", "信息", "处理方式"), ("info", "有限输入", "已验证", "只读检查")],
            "主结果质量门": [("Verification ID", "检查项", "是否通过", "证据", "判定关系", "阈值或容差",
                          "实际值", "证据工作表", "阈值来源"),
                         ("PQ-Q1-01", "方程残差", True, "原系数回代", "abs<=", 1e-8, 0, "均衡残差", "solver_tolerance"),
                         ("PQ-Q1-02", "系数范围", True, "核对收敛命题前提", "abs<=", 1e-8, 0, "约束违反检查", "mathematical_definition")],
            "约束违反检查": [("约束编号", "约束含义", "违反量", "容差", "是否满足"), ("C1", "0<a<2", 0, 1e-8, True)],
            "均衡残差": [("主体或均衡", "残差", "容差", "是否满足"), ("a*x=b", 0, 1e-8, True)],
            "状态明细": [("记录键", "状态", "数值", "单位"), ("0001", "解", 4, "无量纲")],
        }
    return {
        "运行配置": [("项目", "值"), ("execution_owner", "user"), ("execution_profile", "full_fidelity"), ("stage", "primary")],
        "核心指标": [("指标", "数值"), ("全网峰值", 16)],
        "数据审计": [("等级", "检查项", "信息", "处理方式"),
                 ("Info", "事件时刻", "未触发事件的时刻缺失", "保留空值、状态与原因")],
        "主结果质量门": [("Verification ID", "检查项", "是否通过", "证据", "判定关系", "阈值或容差", "实际值", "证据工作表", "阈值来源"),
                     ("PQ-Q1-01", "逐站峰值", True, "每站保留全部并列峰时", ">=", 2, 2, "站点峰值", "mathematical_definition")],
        "综合评分": [("对象", "综合评分"), ("A", 9), ("B", 7)],
        "站点峰值": [("记录键", "站点", "峰值", "时刻", "单位", "时间单位"),
                 ("ties-A-2", "A", 9, 2, "1", "s"), ("ties-A-6", "A", 9, 6, "1", "s"),
                 ("ties-B-2", "B", 7, 2, "1", "s"), ("ties-B-4", "B", 7, 4, "1", "s")],
        "事件状态": [("站点", "状态", "时刻", "原因"), ("A", "已触发", 2, "达到阈值"),
                 ("B", "未触发", None, "全部采样值低于阈值")],
        "执行停止证据": [("迭代或样本数", "指标", "数值", "单位"), (4, "末采样时刻", 6, "s")],
    }


def _execute_primary(repo, root, state, proof):
    from reading_numeric_fixture import HEADER, execute_stage

    config = {"stage": "primary", "problem_name": "问题一", "solver_backend": "python",
              "solver": "direct" if proof else "sample_enumeration", "random_seed": 2026,
              "tolerance": 1e-8, "iteration_or_time_limit": "direct" if proof else "all four samples",
              "expected_workbook": PATHS["workbook"]}
    if proof:
        program = '''
def main():
    config = RUN_CONFIG
    run = StageRun(__file__, config)
    inputs = json.loads(run.inputs.values["model"])
    coefficient, right_hand_side = inputs["coefficient"], inputs["right_hand_side"]
    assert 0 < coefficient < 2 and all(math.isfinite(v) for v in inputs.values())
    solution = right_hand_side / coefficient
    residual = abs(coefficient * solution - right_hand_side)
    violation = max(0, -coefficient, coefficient - 2)
    tolerance = config["tolerance"]
    passed = residual <= tolerance
    tables = {
        "运行配置": run.receipt(count=1, reason="direct_solve_completed", solver_version=platform.python_version()),
        "核心指标": [("指标", "数值"), ("解", solution), ("绝对方程残差", residual)],
        "数据审计": [("等级", "检查项", "信息", "处理方式"), ("info", "有限输入", "已验证", "只读检查")],
        "主结果质量门": [("Verification ID", "检查项", "是否通过", "证据", "判定关系", "阈值或容差", "实际值", "证据工作表", "阈值来源"),
                     ("PQ-Q1-01", "方程残差", passed, "原系数回代", "abs<=", tolerance, residual, "均衡残差", "solver_tolerance"),
                     ("PQ-Q1-02", "系数范围", violation <= tolerance, "核对收敛命题前提", "abs<=", tolerance, violation, "约束违反检查", "mathematical_definition")],
        "约束违反检查": [("约束编号", "约束含义", "违反量", "容差", "是否满足"), ("C1", "0<a<2", violation, tolerance, violation <= tolerance)],
        "均衡残差": [("主体或均衡", "残差", "容差", "是否满足"), ("a*x=b", residual, tolerance, passed)],
        "状态明细": [("记录键", "状态", "数值", "单位"), ("0001", "解", solution, "无量纲")],
    }
    return run.write(tables)
if __name__ == "__main__":
    print(main())
'''
    else:
        original = (repo / "tests/fixtures/r2_answer_delivery/python_primary.py").read_text(encoding="utf-8")
        functions = [ast.get_source_segment(original, node) for node in ast.parse(original).body
                     if isinstance(node, ast.FunctionDef) and node.name in {"solve", "apply_submission_formats"}]
        program = "\n\n".join(functions) + '''

def serialize_workbook(tables):
    book = openpyxl.Workbook()
    book.remove(book.active)
    try:
        for name, rows in tables.items():
            sheet = book.create_sheet(name)
            for row in rows:
                sheet.append(row)
        apply_submission_formats(book)
        result = BytesIO()
        book.save(result)
        return result.getvalue()
    finally:
        book.close()

def main():
    config = RUN_CONFIG
    run = StageRun(__file__, config)
    payload = json.loads(run.inputs.values["model"])
    tables = solve(payload, "ties")
    observed_stations = {row[1] for row in tables["站点峰值"][1:]}
    count = len(observed_stations)
    required = len(payload["stations"])
    tables["主结果质量门"] = [("Verification ID", "检查项", "是否通过", "证据", "判定关系", "阈值或容差", "实际值", "证据工作表", "阈值来源"),
        ("PQ-Q1-01", "逐站峰值", count >= required, "每站保留全部并列峰时", ">=", required, count, "站点峰值", "mathematical_definition")]
    tables["综合评分"] = [("对象", "综合评分"), *[(station, max(samples)) for station, samples in zip(payload["stations"], payload["cases"]["ties"])]]
    tables["运行配置"] = run.receipt(count=len(payload["times"]), reason="all_samples_enumerated", solver_version=platform.python_version())
    return run.write(tables, serializer=serialize_workbook)
if __name__ == "__main__":
    print(main())
'''
    return execute_stage(repo, root, state, HEADER + program, config, input_relative=PATHS["input"])


def _identity(binding, proof):
    if proof:
        return {
            "schema_version": "1.0.0", "question": "Q1", "research_object": "一阶仿射递推的长期水平",
            "data_scope": [{"id": "D1", "source": "input.json", "role": "系数、常数与初值"}],
            "variables": [{"id": "V1", "symbol": "x_k", "role": "state", "unit": "1", "domain": "real"}],
            "parameters": [{"id": f"P{i}", "symbol": symbol, "unit": "1"}
                           for i, symbol in enumerate(("a", "b", "x_0"), 1)],
            "assumptions": [{"id": "A1", "statement": "0<a<2，b 在递推中保持恒定"}],
            "objective": {"sense": "report", "expression": "lim x_k"},
            "constraints": [{"id": "C1", "expression": "x_(k+1)=(1-a)x_k+b"}],
            "preprocessing_decision": "not_needed", "algorithm_semantics": {"method": "solve ax=b by division"},
            "dependencies": [],
        }
    identity = binding.station_answer_identity()
    identity["data_scope"][0]["source"] = "input.json#cases.ties"
    for variable in identity["variables"]:
        variable["unit"] = "s" if variable["id"] == "V_peak_times" else "1"
    identity["parameters"] = [{"id": "P1", "symbol": "h", "unit": "1", "value": 8}]
    identity["variables"].append({"id": "V_event", "symbol": "t_i", "role": "derived", "unit": "s",
                                  "expression": "min{t:c_it>=h} if nonempty, else untriggered"})
    identity["objective"]["expression"] = "report p_i,T_i,t_i and max_t s_t"
    identity["algorithm_semantics"].update(event_rule="first sampled threshold crossing", stop="all four samples")
    return identity


def _planning_tables(variant):
    proof = variant == "proof"
    mode = "not_needed" if proof else variant
    proposition = "current" if proof else "not_assessed"
    roles = ("F1 final_model_relation; F2 key_bridge_relation" if proof else
             "F1 final_model_relation; F2 final_model_relation; F3 final_model_relation")
    pack = PROOF_PACK if proof else ALGORITHM_PACK
    tables = (
        "### 逐问写作能力预检\n\n"
        "| 小问 | Formula Roles | Core Model Summary | Proposition / Proof | Algorithm Presentation | 需加载的条件资源 | Full Reasoning | Preflight Status |\n"
        "|---|---|---|---|---|---|---|---|\n"
        f"| Q1 | {roles} | inline | {proposition} | {mode} | {SUMMARY_SOURCE}, {pack}, {LATEX_SOURCE} | no | current |\n\n"
        "### 命题与证明规划\n\n"
        f"- 当前计划命题数：{int(proof)}\n- 当前命题状态：`{proposition}`\n\n"
        "| 命题ID | 对应小问 | 名称与类型 | 前提/定义域 | 核心结论 | 证明等级 | 下游模型/计算作用 | 失效边界 | 状态 |\n"
        "|---|---|---|---|---|---|---|---|---|\n"
    )
    if proof:
        p = PROPOSITION
        tables += (f"| P1 | Q1 | {p['title']}（稳定性） | {p['assumptions_and_domain']} | {p['conclusion']} | "
                   f"A | {p['modeling_effect']} | {p['failure_boundary']} | current |\n")
    return tables


def _trace(variant, anchor):
    if variant == "proof":
        return (
            "- 算法流程呈现：`not_needed`\n- 关联命题：`P1`\n\n" + FORMULA_HEADER +
            "| F1 | Q1 | final_model_relation | 题给递推的常值解 | a 非零 | 令相邻两期相等，解得 x*=b/a | "
            f"P1、长期水平计算 | {anchor}，核心指标!B2、均衡残差!A2:D2 | closed |\n"
            "| F2 | Q1 | key_bridge_relation | 递推与 F1 | 实数初值、0<a<2 | "
            "相减后归纳得 e_k=(1-a)^k e_0 | P1 的收敛证明 | final_latex/sections/06_question1.tex#eq:p1-error | closed |"
        )
    return (
        f"- 算法流程呈现：`{variant}`\n- 关联 Algorithm ID：`A1`\n- 代码实现锚点：`{anchor}`\n\n" + FORMULA_HEADER +
        "| F1 | Q1 | final_model_relation | 逐站峰值和全部峰时 | 双站采样 | 取最大值再取全部等值时刻 | A1 | 站点峰值!A2:F5 | closed |\n"
        "| F2 | Q1 | final_model_relation | 首次达阈 | 观测、阈值 | 首个大于等于阈值的时刻，空集记未触发 | A1 | 事件状态!A2:D3 | closed |\n"
        "| F3 | Q1 | final_model_relation | 全网同步峰值 | 同时刻双站观测 | 逐时求和后取最大值 | A1 | 核心指标!B2 | closed |\n\n"
        "#### Algorithm Trace\n\n"
        "| Algorithm ID | 小问 | 角色 | 输入/状态 | 核心操作 | 循环/分支/阶段 | Formula/Proposition/Constraint 锚点 | 终止条件 | 输出 | 代码锚点 | 呈现模式 | 状态 |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|\n"
        "| A1 | Q1 | solver | 双站同步序列与阈值 8 | 逐站取全部峰时、首次达阈，再取全网同步峰值 | "
        "遍历站和时刻；区分触发与未触发 | F1/F2/F3 | 全部 4 个采样点，末时刻 6 s | "
        f"站点峰值、事件状态、核心指标、执行停止证据 | {anchor} | {variant} | current |"
    )


def _declare_current_paper(state, proof):
    if state["project"].get("evidence_format") != "2.0.0":
        return
    metric, value = ("解", "4") if proof else ("全网峰值", "16")
    # Declare the existing manuscript and its required numerical consumption.
    state["paper_framework"].update({
        "claim_consumption_policy": {
            "protocol_version": "2.0.0",
            "paper_source": {"format": "latex", "entrypoint": PATHS["entrypoint"]},
            "required_consumptions": [{"claim_id": "presentation_result", "fragment_kinds": ["question_model_text"]}],
            "figure_bindings": [],
        },
        "numeric_profile": [{"id": "N1", "metric": metric, "unit": "1", "display_form": "integer", "status": "current"}],
        "claim_evidence": {
            "protocol_version": "1.0.0",
            "sources": [{"id": "result", "question": "Q1", "stage": "primary", "artifact_role": "solution_workbook",
                "selector": {"sheet": "核心指标", "header_row": 1, "row_key": {"指标": metric},
                    "expected_cardinality": 1, "value_type": "scalar", "value_column": "数值",
                    "identity_columns": {"metric": "指标"}, "unit": {"kind": "numeric_profile", "profile_id": "N1"}}}],
            "derivations": [],
            "claims": [{"id": "presentation_result", "scope": "Q1", "kind": "computational", "text": f"{metric}为 {value}。",
                "evidence": [{"ref": "source:result", "relation": "supports"}],
                "assertion": {"evidence_ref": "source:result", "value": value, "unit": "1"}}],
        },
    })


def build(repo: Path, root: Path, variant: str, binding) -> dict:
    from artifact_fingerprint import combined_hash, sha256_file

    request = REQUESTS[variant]
    proof = variant == "proof"
    paths = {role: root / relative for role, relative in PATHS.items()}
    for path in paths.values():
        path.parent.mkdir(parents=True, exist_ok=True)
    fixtures = repo / "tests/fixtures"
    folder = fixtures / ("solver_backends" if proof else "r2_answer_delivery")
    if proof:
        inputs = {"coefficient": 0.5, "right_hand_side": 2, "x0": 1}
    else:
        inputs = json.loads((folder / "input.json").read_text(encoding="utf-8"))
        inputs["threshold"] = 8
    paths["input"].write_bytes((json.dumps(inputs, ensure_ascii=False, indent=2) + "\n").encode())
    paths["body"].write_bytes(BODY[variant].encode())
    paths["entrypoint"].write_bytes(ENTRYPOINT.encode())
    anchor = PATHS["code"] + ("#main" if proof else "#solve")
    locations = ("核心指标!B2:B3、均衡残差!A2:D2、状态明细!A2:D2" if proof else
                 "站点峰值!A2:F5、事件状态!A2:D3、核心指标!B2、执行停止证据!A2:D2")
    identity = _identity(binding, proof)
    task = ("给定递推关系，证明任意初值收敛，计算指定参数下的稳态水平并回代。"
            if proof else "汇报每站峰值和全部峰时、首次达阈事件与全网同步峰值，说明计算停止位置。")
    summary = ("稳态 4，绝对残差 0。" if proof else
               "A 站 9（2、6 秒），B 站 7（2、4 秒）。A 站 2 秒触发，B 站未触发。全网峰值 16，末时刻 6 秒。")
    inline_summary = ("正文由误差恒等式推出收敛，再用 ax=b 求稳态。" if proof else
                      "正文直接给出逐站峰时、首次达阈与全网同步峰值三项采样规则。")
    framework = binding.framework(identity, prose=task).replace(
        "### Q1", "## 当前有效口径\n本项目仅有第一问，无上游依赖。\n\n" + _planning_tables(variant)
        + "\n## 各问模型与结果\n\n### Q1", 1
    ).replace("#### 当前模型口径", f"- 核心模型收束：`inline`\n- 收束依据：{inline_summary}\n"
              "- Writing Capability Preflight：`current`\n\n#### 当前模型口径", 1)
    framework = framework.replace("待求解。", f"{summary}\n{PATHS['workbook']}：{locations}。\n\n{_trace(variant, anchor)}")
    framework += (f"\n## 当前写作选择\n本问正文位于 {PATHS['body']}#sec:q1。\n"
                  "\n## 图表证据链\n本问使用结果工作表。\n\n## 待办与缺口\n" + request + "\n")
    if not proof:
        framework += "\n本例求解入口为 `python 问题一求解/问题一求解.py --input model=input.json`，对应 " + anchor + "。\n"
    paths["framework"].write_bytes(framework.encode())
    question = binding.structured_question(identity)
    section = binding.SEMANTIC.question_sections(framework)["Q1"]
    question["semantic_text_hash"] = binding.SEMANTIC.inspect_question_semantics(section, "Q1")["semantic_text_hash"]
    question.update(artifacts_stale=False, stale_layers=[],
                    status="designed", selected_model=identity["research_object"], framework_section="### Q1：第一问",
                    result_summary_status="current", result_summary_anchor="#### 结果摘要",
                    classification={"objective": "explanation" if proof else "evaluation", "structures": ["temporal"]},
                    capabilities=dict(has_explicit_constraints=proof, requires_feasibility_check=False,
                                      requires_equilibrium_residual=proof, requires_conservation_residual=False,
                                      requires_discretization_check=False, requires_convergence_diagnostic=False),
                    validated_semantic_revision=question["semantic_revision"], depends_on=[], paper_source=PATHS["body"],
                    primary_execution_status="not_started", result_quality_status="pending", result_analysis_status="not_required",
                    result_analysis_requirement_reason="题目所需结果由原方程回代或全样本枚举给出。",
                    execution_note="维护演练：实际运行固定样本并验收工作簿，模型审查与批准为合成记录。",
                    proposition_refs=["P1"] if proof else [])
    fragment = dict(id="paper.Q1.model", kind="question_model_text", scope="Q1", depends_on=["Q1"],
                    anchor="sec:q1", source_file=PATHS["body"], status="current")
    state = {"project": {"competition": "CUMCM", "problem": "A", "current_phase": "solve_validate"},
             "preprocessing": {"decision": "not_needed", "status": "not_applicable"}, "subproblems": {"Q1": question},
             "execution": {"solver_backend": "python", "solver_backend_selection_reason": "现有确定性求解与结果证据"},
             "paper_framework": {"path": PATHS["framework"], "version": "v0.8-project-memory", "mode": "compact",
                                "last_sync_scope": "Q1 现行模型、预检、正文与结果位置", "sync_status": "current",
                                "sha256": sha256_file(paths["framework"]),
                                "paper_fragments": [fragment], "proposition_count": int(proof),
                                "proposition_status": "current" if proof else "not_assessed",
                                "propositions": [PROPOSITION] if proof else []}}
    state = _execute_primary(repo, root, state, proof)
    question = state["subproblems"]["Q1"]
    question.update(status="written", result_summary_status="current", artifacts_stale=False, stale_layers=[],
                    result_analysis_status="not_required", analysis_execution_status="not_required",
                    result_analysis_requirement_reason="题目所需结果由原方程回代或全样本枚举给出。")
    for fragment in state["paper_framework"]["paper_fragments"]:
        fragment["status"] = "current"
    state["project"]["current_phase"] = "writing_latex"
    state["paper_framework"].update(sync_status="current", sha256=sha256_file(paths["framework"]))
    _declare_current_paper(state, proof)
    paths["state"].write_bytes(yaml.safe_dump(state, allow_unicode=True, sort_keys=False).encode())
    return {"variant": variant, "request": request, "paths": PATHS.copy(),
            "condition": "current_proof_presentation" if proof else "current_algorithm_presentation",
            "full_condition": "proposition_or_proof" if proof else "stepwise_or_pseudocode"}


def _presentation_facts(framework, state, request):
    from validate_model_paper_framework import (
        TRACE_HEADERS, _FrameworkFacts, _extract_scalar, _parse_preflight_formula_roles, _proposition_rows,
    )

    tables = _FrameworkFacts(framework)
    rows = [row.cells for row in tables.rows["preflight"] if row.cells[0] == "Q1"]
    if tables.issues or len(rows) != 1 or len(rows[0]) != 8:
        raise ValueError(f"Q1 requires one complete writing preflight row: {tables.issues}")
    row = rows[0]
    section = tables.sections["Q1"]
    if (row[2] != _extract_scalar(section, "核心模型收束") or row[2] != "inline"
            or row[4] != _extract_scalar(section, "算法流程呈现")
            or row[6:] != ["no", "current"] or _extract_scalar(section, "Writing Capability Preflight") != "current"):
        raise ValueError("Q1 Core Model Summary, presentation mode or preflight is unresolved")
    formulas = [item.cells for item in tables.rows["formula"] if item.associated_questions == {"Q1"}]
    role_map, role_issues = _parse_preflight_formula_roles(row[1])
    if (not formulas or role_issues or any(len(f) != 9 or f[8] != "closed" or not all(f[3:8]) for f in formulas)
            or len(role_map) != len(formulas) or role_map != {f[0]: f[2] for f in formulas}):
        raise ValueError("Q1 preflight formula roles and closed Formula Trace differ")
    traces = [item.cells for item in tables.rows["algorithm"] if item.associated_questions == {"Q1"}]
    plan = state["paper_framework"]
    question = state["subproblems"]["Q1"]
    propositions = [p for p in plan["propositions"] if p["related_question"] == "Q1"]
    proof_rows = dict(_proposition_rows(framework))
    if (plan["proposition_count"] != len(propositions) or plan["proposition_status"] != row[3]
            or _extract_scalar(framework, "当前计划命题数") != str(len(propositions))):
        raise ValueError("Q1 preflight and State have different proposition plans")
    if propositions:
        p = PROPOSITION
        expected = ["P1", "Q1", f"{p['title']}（稳定性）", p["assumptions_and_domain"], p["conclusion"], "A",
                    p["modeling_effect"], p["failure_boundary"], "current"]
        if (propositions != [p] or proof_rows != {"P1": expected} or question["proposition_refs"] != ["P1"]
                or row[3:5] != ["current", "not_needed"] or traces or _extract_scalar(section, "关联命题") != "P1"
                or role_map != {"F1": "final_model_relation", "F2": "key_bridge_relation"}):
            raise ValueError("Q1 requires an existing complete current P1 proof with its final and bridge relations")
        variant, condition, full_condition, pack = "proof", "current_proof_presentation", "proposition_or_proof", PROOF_PACK
    else:
        if (proof_rows or question["proposition_refs"] or row[3] != "not_assessed" or len(traces) != 1
                or len(traces[0]) != 12 or not all(traces[0]) or traces[0][-1] != "current"):
            raise ValueError("Q1 requires one complete current Algorithm Trace")
        trace = traces[0]
        variant = trace[10]
        if (variant not in {"stepwise", "pseudocode"} or variant != row[4]
                or trace[:3] != ["A1", "Q1", "solver"] or trace[0] != _extract_scalar(section, "关联 Algorithm ID")
                or trace[9] != _extract_scalar(section, "代码实现锚点") or trace[9] != question["code"] + "#solve"
                or role_map != dict.fromkeys(("F1", "F2", "F3"), "final_model_relation")
                or set(trace[6].split("/")) != set(role_map)):
            raise ValueError("Q1 preflight, Algorithm Trace and solver reference disagree")
        condition, full_condition, pack = "current_algorithm_presentation", "stepwise_or_pseudocode", ALGORITHM_PACK
    if set(row[5].split(", ")) != {SUMMARY_SOURCE, pack, LATEX_SOURCE}:
        raise ValueError("Q1 preflight is missing a required resource")
    if request != REQUESTS[variant]:
        raise ValueError(f"Q1 request does not match the {variant} presentation-only edit")
    return {"variant": variant, "condition": condition, "full_condition": full_condition,
            "preflight": dict(zip(TRACE_HEADERS["preflight"], row)), "formula_trace": formulas, "algorithm_trace": traces}


def observe(root: Path, metadata: dict) -> dict:
    from artifact_fingerprint import combined_hash_from_entries
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter
    from semantic_identity import inspect_question_semantics, question_sections

    paths = metadata["paths"]
    contents = {role: (root / relative).read_bytes() for role, relative in paths.items()}
    files = [{"role": role, "path": paths[role], "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
             for role, raw in contents.items()]
    hashes = {entry["role"]: entry["sha256"] for entry in files}
    texts = {role: raw.decode("utf-8") for role, raw in contents.items() if role != "workbook"}
    state = yaml.safe_load(texts["state"])
    decision = _presentation_facts(texts["framework"], state, metadata["request"])
    if any(decision[key] != metadata[key] for key in ("variant", "condition", "full_condition")):
        raise ValueError("requested reading conditions disagree with the current paper and project facts")
    variant = decision["variant"]
    proof = variant == "proof"
    paper, question = state["paper_framework"], state["subproblems"]["Q1"]
    fragment = paper["paper_fragments"][0]
    semantic = inspect_question_semantics(question_sections(texts["framework"])["Q1"], "Q1")
    claim_check = None
    if state["project"].get("evidence_format") == "2.0.0":
        from claim_evidence import inspect_project
        from paper_policy import selected_paper_source
        from stage_inputs import reobserve_accepted_roles
        if selected_paper_source(state) != ("latex", paths["entrypoint"]):
            raise ValueError("selected manuscript differs from the observed entrypoint")
        checked = inspect_project(root)
        if checked["status"] != "evidence_checked" or checked["errors"]:
            raise ValueError(f"presentation result declaration failed B1: {checked['errors']}")
        claim_check = {key: checked[key] for key in ("status", "sources", "claims")}
        observed = reobserve_accepted_roles(root, question["solver_execution"]["primary"]["input_members"], state)
        if observed["issues"]:
            raise ValueError(observed["issues"])
        data_hash = observed["semantic_data_sha256"]
    else:
        data_hash = combined_hash_from_entries([(paths["input"], hashes["input"])])
    import stage_code
    _, config = stage_code.parse_stage_config(root / paths["code"])
    code_bundle = stage_code.stage_code_fingerprint(root, root / paths["code"], config["code_dependencies"])["bundle_sha256"]
    artifact_hashes = {"data": data_hash, "primary_code": hashes["code"], "solution_workbook": hashes["workbook"]}
    if (paper["sync_status"] != "current" or paper["sha256"] != hashes["framework"] or paper["path"] != paths["framework"]
            or question["status"] != "written" or question["result_summary_status"] != "current"
            or not all(anchor in texts["framework"].splitlines() for anchor in (question["framework_section"], question["result_summary_anchor"]))
            or fragment["status"] != "current" or fragment["source_file"] != paths["body"]
            or question["artifacts_stale"] or question["human_model_approval_status"] != "approved"
            or question["model_challenge_status"] != "passed" or question["primary_execution_status"] != "accepted"
            or question["result_quality_status"] != "passed" or question["result_analysis_status"] != "not_required"
            or question["depends_on"] != semantic["identity"]["dependencies"]
            or not (question["semantic_revision"] == question["validated_semantic_revision"] == question["approved_semantic_revision"])
            or not (semantic["semantic_identity_hash"] == question["semantic_identity_hash"]
                    == question["validated_semantic_identity_hash"] == question["approved_semantic_identity_hash"])
            or question["semantic_text_hash"] != semantic["semantic_text_hash"]
            or any(question[field].get(key) != value for field in ("artifact_hashes", "validated_artifact_hashes") for key, value in artifact_hashes.items())
            or not (data_hash == question["data_hash"] == question["validated_data_hash"])
            or not (code_bundle == question["solver_execution"]["primary"]["bundle_sha256"]
                    == question["solver_execution"]["primary"]["validated_bundle_sha256"])
            or (paths["code"], paths["workbook"], paths["body"]) !=
               (question["code"], question["solution_workbook"], question["paper_source"])):
        raise ValueError(f"{variant}: project evidence is stale")
    anchor = metadata["paths"]["code"] + ("#main" if proof else "#solve")
    expected_source = (("def main():", "solution = right_hand_side / coefficient", "residual = abs(coefficient * solution - right_hand_side)")
                       if proof else ("def solve(payload, scenario):", "if value == peak:", 'value >= payload["threshold"]',
                                      "triggered[0] if triggered else None", "max(sum(row[index]", "times[-1]"))
    if (anchor not in texts["framework"] or "待求解" in texts["framework"] or texts["body"] != BODY[variant]
            or texts["entrypoint"] != ENTRYPOINT
            or any(token not in texts["code"] for token in expected_source)):
        raise ValueError(f"{variant}: paper, implementation and framework disagree")
    inputs = json.loads(texts["input"])
    if proof:
        if paper["propositions"] != [PROPOSITION] or inputs != {"coefficient": 0.5, "right_hand_side": 2, "x0": 1}:
            raise ValueError("P1 assumptions, status or inputs differ")
    elif (f"| {variant} | current |" not in texts["framework"] or inputs["stations"] != ["A", "B"]
          or inputs["times"] != [0, 2, 4, 6] or inputs["threshold"] != 8
          or inputs["cases"]["ties"] != [[1, 9, 4, 9], [0, 7, 7, 2]]):
        raise ValueError(f"{variant}: A1 trace or samples differ")

    cells = []
    book = load_workbook(BytesIO(contents["workbook"]), read_only=True, data_only=True)
    try:
        evidence = _sheets(proof)
        if set(book.sheetnames) != set(evidence):
            raise ValueError(f"{variant}: workbook sheet names differ")
        for name, rows in evidence.items():
            sheet = book[name]
            if name == "运行配置":
                continue
            if list(sheet.values) != rows:
                raise ValueError(f"{variant}: inconsistent workbook evidence in {name}")
            for r, row in enumerate(sheet.iter_rows(min_row=2), 2):
                for c, cell in enumerate(row, 1):
                    if name == "站点峰值" and c in (3, 4) and cell.number_format != ("0.00" if c == 3 else "0.0"):
                        raise ValueError("station peak or time display precision changed")
                    cells.append({"sheet": name, "cell": f"{get_column_letter(c)}{r}", "value": cell.value})
    finally:
        book.close()
    sizes = {entry["role"]: entry["bytes"] for entry in files}
    algorithm = None if proof else {"id": "A1", "mode": variant, "status": "current", "scenario": "ties"}
    facts = {"question": "Q1", "fragment": fragment, "presentation": decision, "semantic_identity_hash": semantic["semantic_identity_hash"],
             "proposition": paper["propositions"], "algorithm": algorithm, "inputs": inputs, "code_anchor": anchor}
    return {"files": files, "project_text_bytes": sum(sizes.values()) - sizes["workbook"], "workbook_bytes": sizes["workbook"],
            "workbook_cells": cells, "facts": facts, "claim_evidence": claim_check,
            "task_code_executed": True, "synthetic_fixture": True}
