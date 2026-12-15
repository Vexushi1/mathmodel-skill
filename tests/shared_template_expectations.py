"""Business expectations for the shared starter and a Word-only, read-only review."""
from __future__ import annotations

from copy import deepcopy
import json
import subprocess
from functools import lru_cache
import sys

import yaml

from g1a_current_behavior import LOADER, section_index_ranges, sha256


TEMPLATE = "templates/latex/cumcm/hsk"
MANIFEST = f"{TEMPLATE}/template_manifest.yaml"
RUNTIME = "core/writing_runtime_contract.yaml"
PROTOCOL = "modules/05_writing/paper_writing_protocol.md"
ADAPTER = "modules/05_writing/latex.md"
OUTPUT = "core/output_contract.yaml"
FIGURE = "modules/04_figure_evidence.md"
MECHANISM_QA = "templates/figure/mechanism_qa.md"
MATLAB_README = "templates/matlab/README.md"
PRIOR_PUBLICATION_HEADING = "## Publication Rendering Grammar：成熟论文图实现层"
PRIOR_MECHANISM_HEADING = "## A 类：机理与推导图"
PRIOR_PREPROCESSING_FIGURE_HEADING = "## B 类：项目级预处理证据图"
MECHANISM_REVIEW = "mechanism_review_in_scope"
MATLAB_PLOT_API = "matlab_plot_api_in_scope"
PREPROCESSING_FIGURE = "project_level_preprocessing_figure_is_in_scope"

PRIOR_REVIEW_FIGURE_HEADINGS = [
    "## C 类：各问结果图合同", "## Figure Evidence 层级",
    "## Figure Portfolio Scientific Quality Gate", "## Missing Scientific Evidence Check",
    PRIOR_PUBLICATION_HEADING, "## 图题、配色与风格", "## 入文闭环",
]
PRIOR_FIGURE_PROFILE_HEADINGS = {
    "figure_design": [
        "## 正确顺序", "## C 类：各问结果图合同", "## Figure Evidence 层级",
        "## Scientific Figure Synthesis Gate：从证据结构设计 Figure",
        "## Basic-form Challenge：检查当前表达是否遗漏必要证据",
        "## Composite Encoding Preference：按真实信息增益选择互补编码",
        "## Scientific Rendering Profiles：选定视觉结构后的专属科研表达",
        "## Figure Layout Gate：单图 / 1×2 / 2×2 动态判断",
        "## Figure Enhancement Gate：焦点—上下文信息增强", PRIOR_PUBLICATION_HEADING,
        "## 视觉注意力预算", "## 实表读取规则", "## 图题、配色与风格",
        "## Figure Portfolio Scientific Quality Gate", "## Missing Scientific Evidence Check",
        "## 分析图准入", "## 入文闭环",
    ],
    "figure_style": [
        "## 正确顺序", "### 视觉修改与语义修改分流", "## C 类：各问结果图合同",
        PRIOR_PUBLICATION_HEADING, "## 实表读取规则", "## 图题、配色与风格", "## 入文闭环",
    ],
    "mechanism": ["## 正确顺序", PRIOR_MECHANISM_HEADING, "## 入文闭环"],
    "review": PRIOR_REVIEW_FIGURE_HEADINGS,
}
PRIOR_MECHANISM_REVIEW_BRANCH = {
    "when": "本次审查包含机理、推导图，或其 draw.io 源文件、预览与入文批准。",
    "read": [f"{FIGURE}#A 类：机理与推导图", MECHANISM_QA],
}

PUBLICATION_HEADING = "## 查看当前成图并处理修改"
MECHANISM_HEADING = "## 绘制机理和推导图"
PREPROCESSING_FIGURE_HEADING = "## 绘制项目级预处理图"
PURPOSE = "## 确定每张图要说明什么"
EVIDENCE = "## 按图中实际用量查来源"
NUMERIC = "## 用工作簿生成数值图"
LAYOUT = "## 选择图型和版式"
HANDOFF = "## 将批准图片写入论文"
REVIEW_FIGURE_HEADINGS = [PURPOSE, EVIDENCE, NUMERIC, PUBLICATION_HEADING, HANDOFF]
FIGURE_PROFILE_HEADINGS = {
    "figure_design": [PURPOSE, EVIDENCE, NUMERIC, LAYOUT, PUBLICATION_HEADING, HANDOFF],
    "figure_style": [PUBLICATION_HEADING],
    "mechanism": [PURPOSE, EVIDENCE, MECHANISM_HEADING, PUBLICATION_HEADING, HANDOFF],
    "review": REVIEW_FIGURE_HEADINGS,
}
MECHANISM_REVIEW_BRANCH = {
    **PRIOR_MECHANISM_REVIEW_BRANCH,
    "read": [f"{FIGURE}#{MECHANISM_HEADING[3:]}", MECHANISM_QA],
}
CHART = "templates/figure/chart_selection.md"
PATTERNS = "templates/figure/figure_enhancement_patterns.md"
RESULT_QA = "templates/figure/result_figure_qa.md"
PYTHON_PLOT = "templates/plot/python/README.md"
CHOOSE_CHART = "candidate_visual_structure_is_being_selected"
CHOOSE_PATTERN = "selected_enhancement_requires_an_implementation_pattern"
PRIOR_GENERIC_MANUALS = [
    (CHART, {}, "selecting_or_changing_the_visual_structure"),
    (PATTERNS, {}, "chosen_enhancement_needs_implementation"),
]


def figure_profile_specs(profile, *, current=True, matlab_api=True, plotting_backend=None):
    """Registered business sources for the pinned and current Figure actions, in order."""
    headings = FIGURE_PROFILE_HEADINGS if current else PRIOR_FIGURE_PROFILE_HEADINGS
    now = [(FIGURE, {"headings": list(headings[profile])}, None)]
    later = []
    menu = {"section_index": True} if current else {}
    if profile == "mechanism":
        now.extend([("templates/figure/mechanism_contract.md", {}, None), (MECHANISM_QA, {}, None)])
        later.extend([("templates/figure/mechanism_drawio_spec.yaml", {}, "drawio_backend_selected"),
                      ("templates/figure/mechanism_drawio_patterns.md", {}, "drawio_source_is_being_generated_or_repaired")])
    elif profile in ("figure_design", "figure_style"):
        if not current:
            later.extend(PRIOR_GENERIC_MANUALS)
        if current or profile == "figure_design":
            later.append((CHART, menu, CHOOSE_CHART))
        if profile == "figure_design":
            if current:
                now.append((CHART, {"headings": ["## 按证据选图"]}, None))
            now.append(("templates/figure/result_figure_contract.md", {}, None))
            later.extend([(PATTERNS, menu, CHOOSE_PATTERN),
                          (FIGURE, {"headings": [PREPROCESSING_FIGURE_HEADING if current
                                               else PRIOR_PREPROCESSING_FIGURE_HEADING]}, PREPROCESSING_FIGURE)])
        qa = {"headings": ["## 检查布局和外观"]} if current and profile == "figure_style" else {}
        now.append((RESULT_QA, qa, None))
        if matlab_api and (not current or plotting_backend != "python"):
            later.append((MATLAB_README, menu, MATLAB_PLOT_API))
        if current and plotting_backend != "matlab":
            later.append((PYTHON_PLOT, menu, "python_plot_api_in_scope"))
    else:
        raise ValueError(f"unknown Figure profile: {profile}")
    return {"read_now": now, "conditional": later}


QUESTION_STAGE = "question_model_solution_result_validation"
REASONING = "core/writing_reasoning_contract.yaml"
PROOF_PACK = "packs/artifact/proposition_proof.md"
ALGORITHM_PACK = "packs/artifact/algorithm_flow.md"
ALGORITHM_LATEX = f"{ADAPTER}#5-图表命题和算法环境"
PRIOR_QUESTION_BRANCHES = {
    "proposition_or_proof": {
        "when": ("当前问 preflight 的 derived proposition_proof state 为 planned/current，或 candidate/stale/missing/review_required 需要语义裁决， "
                 "或用户明确要求创建/修改/审查命题、引理、推论、等价性/可行性/单调性证明或误差界；显式请求不得覆盖 stale/missing 冲突。"),
        "read": [REASONING, PROOF_PACK],
        "required_outcome": "命题具有真实下游作用，前提、结论、证明边界和对后续变量/约束/solver/解释的作用闭合；数值实验不得冒充证明。",
    },
    "stepwise_or_pseudocode": {
        "when": ("当前问 preflight 已裁决 Algorithm Trace presentation_mode 为 stepwise 或 pseudocode，而不是 not_needed； "
                 "mode 来自项目状态即可触发，不要求用户 prompt 再出现“伪代码/算法流程”。"),
        "read": [REASONING, ALGORITHM_PACK, ALGORITHM_LATEX],
        "required_outcome": "算法块前说明本题需要与输入，块内只写数学对象和控制逻辑，块后说明输出怎样进入结果或下一阶段，并与真实实现及证据一致。",
    },
}
COMMON_REASONING = ["role", "scope", "rule_governance", "authority_boundaries",
                    "paper_fragment_stale_governance", "adaptive_core_model_summary"]
PRESENTATION_NODES = {
    "proof": [*COMMON_REASONING, "formula_reasoning_chain", "proposition_governance", "proposition_downstream_consequence",
              "claim_strength_calibration", "model_construction_rationale", "solver_justification"],
    "algorithm": [*COMMON_REASONING, "algorithm_presentation", "structure_before_algorithm", "model_solver_validator_roles",
                  "solver_justification", "numerical_parameter_evidence", "claim_strength_calibration", "formula_reasoning_chain"],
}
CURRENT_QUESTION_BRANCHES = {
    "proposition_or_proof": {
        **PRIOR_QUESTION_BRANCHES["proposition_or_proof"],
        "when": ("本问命题为 planned/current、candidate/stale/missing/review_required 需要裁决，或用户明确要求创建、修改、审查命题或证明。 "
                 "仅调整现有证明编号或分页且证据一致时，使用 current_proof_presentation。"),
    },
    "stepwise_or_pseudocode": {
        **PRIOR_QUESTION_BRANCHES["stepwise_or_pseudocode"],
        "when": ("本问 Algorithm Trace 为 stepwise 或 pseudocode 时按项目状态启用，not_needed 跳过。 "
                 "仅调整现有流程排版且证据一致时，使用 current_algorithm_presentation。"),
    },
    "current_proof_presentation": {
        "when": "本问已有完整的 current 证明，本次只调整编号或分页。",
        "read": [f"{REASONING}#{node}" for node in PRESENTATION_NODES["proof"]] + [PROOF_PACK, ALGORITHM_LATEX],
        "required_outcome": "命题编号与正文引用对应，分页后的证明完整，前提、结论和下游用途与原证明一致。",
    },
    "current_algorithm_presentation": {
        "when": "本问已有 current Algorithm Trace，本次只调整既有步骤或伪代码的排版、缩进或行号。",
        "read": [f"{REASONING}#{node}" for node in PRESENTATION_NODES["algorithm"]]
                + [ALGORITHM_PACK, f"{PROTOCOL}#8-模型求解", ALGORITHM_LATEX],
        "required_outcome": "排版后的步骤或伪代码与现行 Trace、实现和工作簿一致，输入、分支、更新、停止条件和输出保持原义。",
    },
}
OTHER_QUESTION_BRANCHES = ["complex_semantic_dispute", "reasoning_example", "model_construction_solution_example"]
CURRENT_FALLBACK_TRIGGERS = [
    "proposition_or_proof_semantics_are_being_created_or_revised",
    "algorithm_trace_semantics_are_being_created_or_revised",
    "question_preflight_requires_semantic_adjudication",
    "model_construction_rationale_or_applicability_is_in_dispute",
    "reduction_provenance_is_in_dispute",
    "solver_precondition_or_fit_is_in_dispute",
    "model_solver_validator_role_is_ambiguous",
    "optimization_semantics_are_in_dispute",
    "cross_question_dependency_is_in_dispute",
    "terminology_or_numeric_profile_semantics_are_in_dispute",
    "citation_evidence_scope_is_in_dispute",
    "title_claim_or_claim_strength_requires_semantic_adjudication",
    "model_or_algorithm_comparison_claim_exceeds_accepted_evidence_scope",
    "final_review_requires_full_authority",
]
PRIOR_FALLBACK_TRIGGERS = ["proposition_or_proof_is_being_created_or_revised", *CURRENT_FALLBACK_TRIGGERS[1:]]

WORD_REVIEW_LOAD = [
    "core/bootstrap.yaml", "core/hsk_core_policy.md", "core/writing_reasoning_contract.yaml",
    "packs/artifact/review.md", "templates/review/final_review_matrix.yaml",
    "packs/artifact/algorithm_flow.md", "packs/competition/cumcm.md", RUNTIME, PROTOCOL, OUTPUT,
    "core/workbook_schema.yaml", ADAPTER, "modules/06_review_delivery.md",
]

REVIEW_PROTOCOL_HEADINGS = [
    "## 按当前模板安排章节", "### 连接段落与各问", "## 写好前置章节", "## 解释模型如何建立",
    "## 说明算法和求解前提", "## 给出结果并检验结论", "## 让图表参与论证", "## 撰写固定格式摘要",
    "## 完成评价与结论并整理附录", "## 统一术语并规范引用和行文",
]
ASSEMBLED_HANDOFF = "### 核对装配后的章节交接"
MODEL_PRESENTATIONS = {
    "optimization_model": ("本问的批准模型含决策变量、优化目标和可行域。", f"{PROTOCOL}#用变量表达优化目标与约束"),
    "nonoptimization_model": ("本问的批准模型用来解释、预测、评价或仿真。", f"{PROTOCOL}#非优化模型的作用关系"),
    "adaptive_core_model_summary": ("逐问预检要求集中展示核心模型或将最终关系写在相邻正文中。",
                                    f"{MANIFEST}#core_model_summary_rendering.semantic_to_rendering_mode"),
}


EXPANSION = "relevant_stage_or_scope_expansion_requires_this_resource"
MODULAR_REVIEW = "current_shared_modular_latex_review"
# Each row names the specific reason a Word-only review may expand to this authority.
WORD_CONDITIONAL = [
    (RUNTIME, {}, EXPANSION),
    (PROTOCOL, {}, EXPANSION),
    (OUTPUT, {}, "current_delivery_scope_or_file_layout_requires_definition"),
    (ADAPTER, {}, EXPANSION),
    (PROTOCOL, {"headings": [ASSEMBLED_HANDOFF]}, MODULAR_REVIEW),
    (MANIFEST, {"yaml_paths": ["paper_skeleton"]}, MODULAR_REVIEW),
    (RUNTIME, {"yaml_paths": ["per_question_writing_capability_preflight"]}, "current_shared_progressive_writing_review"),
    ("modules/05_latex_compile_quality.md", {"headings": ["## 查看当前 PDF 的每一页"]}, "final_latex_pdf_review"),
    ("core/compile_profiles.yaml", {}, "final_latex_pdf_review"),
    (ADAPTER, {"headings": ["## 5. 图、表、命题和算法环境"]}, "algorithm_presentation_review_in_scope"),
    (FIGURE, {"headings": [MECHANISM_HEADING]}, MECHANISM_REVIEW),
    (MECHANISM_QA, {}, MECHANISM_REVIEW),
]


def expected_cumcm_draft(checkout):
    """The test corpus says CUMCM and supplies no edition or official acceptance."""
    metadata = {"directory": TEMPLATE, "manifest": MANIFEST, "entrypoint": f"{TEMPLATE}/hsk_main.tex",
                "compile_profile": "cumcm"}
    authority = yaml.load(checkout.source("config/competition_profiles.yaml"), Loader=LOADER)
    shared = authority["default_latex_template"]
    if any(shared.get(k) != v for k, v in metadata.items()):
        raise ValueError("shared template authority does not select the CUMCM HSK starter")
    if authority["profiles"]["cumcm"]["stable"]["language"] != "zh-CN":
        raise ValueError("CUMCM profile language differs")
    return {**metadata, "contest_profile": "cumcm", "competition": "CUMCM", "language": "zh-CN",
            "edition": None, "edition_rules_verified": False}


def expected_ranges(reference, candidate, path, selectors):
    """Resolve independently from verified source bytes. Cache the pinned reader per checkout."""
    return [list(pair) for pair in _verified_ranges(reference, candidate, path, json.dumps(selectors))]


@lru_cache(maxsize=512)
def _verified_ranges(reference, candidate, path, encoded):
    selectors = json.loads(encoded)
    raw = candidate.source(path)
    if not selectors:
        return [[1, len(raw.splitlines())]]
    if selectors == {"section_index": True}:
        return section_index_ranges(raw, path)
    reference.source("scripts/reading_plan.py")
    query = """import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from reading_plan import SourceReader
print(json.dumps(SourceReader(Path(sys.argv[2])).describe(json.load(sys.stdin))))
"""
    captured = subprocess.check_output(
        [sys.executable, "-I", "-c", query, str(reference.root / "scripts"), str(candidate.root)],
        input=json.dumps({"path": path, **selectors}), text=True,
    )
    row = json.loads(captured)
    if row["sha256"] != sha256(raw) or row["resolution"] != "exact":
        raise ValueError(f"cannot resolve the complete selection from Git: {path}")
    return row["ranges"]


def word_review_expected(reference, candidate):
    return [{"path": path, "selectors": selectors, "origin": "skill", "resolution": "exact",
             "when": when, "ranges": expected_ranges(reference, candidate, path, selectors)}
            for path, selectors, when in WORD_CONDITIONAL]


def word_review_protocol_expected(reference, candidate):
    selectors = {"headings": list(REVIEW_PROTOCOL_HEADINGS)}
    return {"path": PROTOCOL, "selectors": selectors, "origin": "skill", "resolution": "exact",
            "when": None, "ranges": expected_ranges(reference, candidate, PROTOCOL, selectors)}


def figure_expected(reference, candidate, profile):
    selectors = {"headings": list(FIGURE_PROFILE_HEADINGS[profile])}
    return {"path": FIGURE, "selectors": selectors, "origin": "skill", "resolution": "exact",
            "when": None, "ranges": expected_ranges(reference, candidate, FIGURE, selectors)}


def preprocessing_figure_expected(reference, candidate):
    selectors = {"headings": [PREPROCESSING_FIGURE_HEADING]}
    return {"path": FIGURE, "selectors": selectors, "origin": "skill", "resolution": "exact",
            "when": PREPROCESSING_FIGURE,
            "ranges": expected_ranges(reference, candidate, FIGURE, selectors)}


def matlab_plot_expected(reference, candidate):
    selectors = {"section_index": True}
    return {"path": MATLAB_README, "selectors": selectors, "origin": "skill", "resolution": "exact",
            "when": MATLAB_PLOT_API, "ranges": expected_ranges(reference, candidate, MATLAB_README, selectors)}


def _figure_row(reference, source, spec, fallback_field):
    path, selectors, when = spec
    row = {"path": path, "origin": "skill", "resolution": "exact", "when": when,
           "selectors": selectors, "ranges": expected_ranges(reference, source, path, selectors)}
    if fallback_field:
        row["fallback_reason"] = None
    return row


@lru_cache(maxsize=32)
def _reference_profile(checkout, profile):
    router = yaml.load(checkout.source("core/workflow_router.yaml"), Loader=LOADER)
    declaration = router["reading_policy"]["profiles"][profile]
    actual = declaration["read_now"][0]["headings"]
    for current, registered in ((True, FIGURE_PROFILE_HEADINGS), (False, PRIOR_FIGURE_PROFILE_HEADINGS)):
        if actual == registered[profile]:
            has_matlab = any(row.get("when") == MATLAB_PLOT_API for row in declaration.get("conditional", []))
            return current, has_matlab
    raise ValueError("unregistered Figure declaration in reference checkout")


def remap_figure_rows(reference, candidate, profile, group, before, after, observed_before,
                      observed_after, *, plotting_backend=None, fallback_field=False):
    """Map a registered reference declaration to the current one; compare the actual ranges on both sides."""
    target = figure_profile_specs(profile, plotting_backend=plotting_backend)[group]
    variants = [_reference_profile(reference, profile)] if "core/workflow_router.yaml" in reference.blobs else [
        (False, False), (False, True), (True, True),
    ]
    owned = {(path, when) for current in (False, True)
             for path, _, when in figure_profile_specs(profile, current=current)[group]}
    positions = [i for i, row in enumerate(before) if (row["path"], row["when"]) in owned]
    for current, matlab in variants:
        prior = figure_profile_specs(profile, current=current, matlab_api=matlab,
                                    plotting_backend=plotting_backend)[group]
        if [(before[i]["path"], before[i]["selectors"], before[i]["when"]) for i in positions] == prior:
            break
    else:
        raise ValueError(f"missing, duplicated or reordered reference {profile}/{group} sources")
    for i, spec in zip(positions, prior):
        row = {**before[i], "ranges": observed_before[i]["ranges"]}
        if row != _figure_row(reference, reference, spec, fallback_field):
            raise ValueError(f"reference Figure selection differs from its complete Git source: {row['path']}")

    # Generic v11 handbook deferrals came from the inventory and could precede unrelated resources.
    # The v12 action-specific menu follows the inventory, before any project backend CLI.
    if group == "conditional":
        before[:] = [row for i, row in enumerate(before) if i not in positions]
        insertion = next((i for i, row in enumerate(before)
                          if row["when"] == "project_backend_cli_failure_or_explicit_implementation_review"), len(before))
    else:
        if not positions or positions != list(range(positions[0], positions[0] + len(positions))):
            raise ValueError("reference Figure sources are separated or missing")
        insertion = positions[0]
        del before[insertion:insertion + len(positions)]
    replacement = [_figure_row(reference, candidate, spec, fallback_field) for spec in target]
    before[insertion:insertion] = replacement
    indices = set(range(insertion, insertion + len(replacement)))
    for i in sorted(indices):
        if i < len(after):
            after[i]["ranges"] = observed_after[i]["ranges"]
    return indices


class WritingDeclarationLoader(LOADER):
    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ValueError("duplicate key in the Git writing runtime declaration")
        return mapping


def writing_declarations(checkout):
    runtime = yaml.load(checkout.source(RUNTIME), Loader=WritingDeclarationLoader)
    return (runtime["template_first_progressive_authoring"]["stages"],
            runtime["semantic_capabilities"]["load_full_reasoning_authority_when_any"])


def question_conditions(stages):
    questions = [stage for stage in stages if stage["id"] == QUESTION_STAGE]
    if len(questions) != 1:
        raise ValueError("question writing stage is missing or duplicated")
    return questions[0]["conditional_reads_before_relevant_passage"]


def expected_protocol_groups(stage_id):
    """Independent authoring selections; all interleaved non-prose resources keep their positions."""
    review = [title.split(" ", 1)[1] for title in REVIEW_PROTOCOL_HEADINGS]
    handoff = ASSEMBLED_HANDOFF.split(" ", 1)[1]
    return {
        "problem_restatement": [["问题重述"]],
        "problem_analysis": [["问题分析"]],
        "assumptions_symbols_and_preparation": [["模型假设与符号说明", "数据说明与预处理", "多问共用的数学基础"]],
        QUESTION_STAGE: [["确认本轮写作输入", "按当前模板安排章节", "连接段落与各问", "从条件推出关键公式",
                          "说明化简和核心模型", "说明算法和求解前提", "给出结果并检验结论", "统一术语并规范引用和行文"]],
        "evaluation_references_conclusion_appendix": [["完成评价与结论并整理附录", "统一术语并规范引用和行文"]],
        "abstract_title_and_keywords": [["撰写固定格式摘要"]],
        "draft_semantic_review": [review, [handoff]],
        "ai_cleanup": [["连接段落与各问", "统一术语并规范引用和行文"]],
        "final_review_and_delivery": [[*review, handoff]],
    }.get(stage_id, [])


def remap_writing_reads(reads, groups):
    result = []
    position = 0
    i = 0
    while i < len(reads):
        if not reads[i].startswith(PROTOCOL + "#"):
            result.append(reads[i])
            i += 1
            continue
        while i < len(reads) and reads[i].startswith(PROTOCOL + "#"):
            i += 1
        if position >= len(groups):
            raise ValueError("unexpected writing source group")
        result.extend(f"{PROTOCOL}#{title}" for title in groups[position])
        position += 1
    if position != len(groups):
        raise ValueError("missing writing source group")
    return result


WRITING_GATES = {
    QUESTION_STAGE: ("通过 capability preflight 后逐问核对建模依据与边界、模型闭合、求解依据和步骤、直接答案及适用检验。"
                     "按“让图表参与论证”回填实际引用。简单题可合并标题，复杂题按求解步骤分节。"),
    "evaluation_references_conclusion_appendix": "评价有证据，推广有可复核条件，结论不新增主张。外部事实有真实 citation key，关键推导留在正文。",
    "abstract_title_and_keywords": "按“撰写固定格式摘要”核对逐问任务、模型、条件、方法与答案，再核对照或检验。标题、摘要与关键词同页。",
    "problem_analysis": "每问用自然语言串联困难、思路、方法和产出。按 05A 核对章末全题技术路线图、图题和位置。正文与图中均不写公式。",
}


def expected_review_sequence(stages):
    """Apply the declared question and Figure changes to a verified stage sequence."""
    expected = deepcopy(stages)
    branches = question_conditions(expected)
    current = deepcopy(CURRENT_QUESTION_BRANCHES)
    algorithm_reads = current["current_algorithm_presentation"]["read"]
    algorithm_reads[algorithm_reads.index(f"{PROTOCOL}#8-模型求解")] = f"{PROTOCOL}#说明算法和求解前提"
    if "current_proof_presentation" in branches:
        before_flattening = branches["current_algorithm_presentation"]["read"] != algorithm_reads
        known = CURRENT_QUESTION_BRANCHES if before_flattening else current
    else:
        known = PRIOR_QUESTION_BRANCHES
    presentations = {key: {"when": when, "read": [source]} for key, (when, source) in MODEL_PRESENTATIONS.items()}
    extra = presentations if "optimization_model" in branches else {}
    registered = {**known, **extra}
    if list(branches) != [*registered, *OTHER_QUESTION_BRANCHES] or any(
            branches[key] != row for key, row in registered.items()):
        raise ValueError("question proof, algorithm or model declarations differ from the registered source")
    others = {key: branches[key] for key in OTHER_QUESTION_BRANCHES}
    branches.clear()
    branches.update(current)
    branches.update(presentations)
    branches.update(others)
    for stage in expected:
        stage["read_now"] = remap_writing_reads(stage["read_now"], expected_protocol_groups(stage["id"]))
        if stage["id"] == "final_review_and_delivery":
            old = "modules/05_latex_compile_quality.md#终稿检查"
            new = "modules/05_latex_compile_quality.md#查看当前-pdf-的每一页"
            matches = [i for i, source in enumerate(stage["read_now"]) if source in (old, new)]
            if len(matches) != 1:
                raise ValueError("final review must read the current PDF inspection section exactly once")
            stage["read_now"][matches[0]] = new
        if stage["id"] == QUESTION_STAGE:
            preflight = stage["before_write_preflight"]
            preflight["read_now"] = remap_writing_reads(preflight["read_now"], [["让图表参与论证"]])
            preflight["gate"] = preflight["gate"].replace("Protocol §13.0", "“让图表参与论证”")
        if stage["id"] in WRITING_GATES:
            stage["gate"] = WRITING_GATES[stage["id"]]
        elif "gate" in stage:
            stage["gate"] = stage["gate"].replace("Protocol §6.3", "“模型假设与符号说明”")
    required = {"draft_semantic_review", "final_review_and_delivery"}
    found = [stage["id"] for stage in expected if stage["id"] in required]
    if len(found) != len(required) or set(found) != required:
        raise ValueError("review stages are missing or duplicated")
    anchors = [f"{FIGURE}#{heading[3:]}" for heading in REVIEW_FIGURE_HEADINGS]
    legacy = [f"{FIGURE}#{heading[3:]}" for heading in PRIOR_REVIEW_FIGURE_HEADINGS]
    prior = [anchor for anchor in legacy if anchor != f"{FIGURE}#{PRIOR_PUBLICATION_HEADING[3:]}"]
    for stage in expected:
        if stage["id"] not in required:
            continue
        reads = stage["read_now"]
        positions = [i for i, item in enumerate(reads) if item.startswith(FIGURE + "#")]
        actual = [reads[i] for i in positions]
        if actual not in (anchors, legacy, prior) or positions != list(range(positions[0], positions[-1] + 1)):
            raise ValueError("review Figure source membership or order differs")
        reads[positions[0]:positions[-1] + 1] = anchors
        conditions = stage.setdefault("conditional_reads_before_relevant_passage", {})
        branch = conditions.get(MECHANISM_REVIEW)
        if branch not in (PRIOR_MECHANISM_REVIEW_BRANCH, MECHANISM_REVIEW_BRANCH) and (
                branch is not None or actual == anchors):
            raise ValueError("review mechanism condition differs")
        conditions[MECHANISM_REVIEW] = deepcopy(MECHANISM_REVIEW_BRANCH)
    return expected
