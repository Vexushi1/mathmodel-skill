"""Business expectations for the shared starter and a Word-only, read-only review."""
from __future__ import annotations

from copy import deepcopy
import json
import subprocess
import sys

import yaml

from g1a_current_behavior import LOADER, sha256


TEMPLATE = "templates/latex/cumcm/hsk"
MANIFEST = f"{TEMPLATE}/template_manifest.yaml"
RUNTIME = "core/writing_runtime_contract.yaml"
PROTOCOL = "modules/05_writing/paper_writing_protocol.md"
ADAPTER = "modules/05_writing/latex.md"
OUTPUT = "core/output_contract.yaml"
FIGURE = "modules/04_figure_evidence.md"
MECHANISM_QA = "templates/figure/mechanism_qa.md"
MATLAB_README = "templates/matlab/README.md"
PUBLICATION_HEADING = "## Publication Rendering Grammar：成熟论文图实现层"
MECHANISM_HEADING = "## A 类：机理与推导图"
PREPROCESSING_FIGURE_HEADING = "## B 类：项目级预处理证据图"
MECHANISM_REVIEW = "mechanism_review_in_scope"
MATLAB_PLOT_API = "matlab_plot_api_in_scope"
PREPROCESSING_FIGURE = "project_level_preprocessing_figure_is_in_scope"

REVIEW_FIGURE_HEADINGS = [
    "## C 类：各问结果图合同", "## Figure Evidence 层级",
    "## Figure Portfolio Scientific Quality Gate", "## Missing Scientific Evidence Check",
    PUBLICATION_HEADING, "## 图题、配色与风格", "## 入文闭环",
]
FIGURE_PROFILE_HEADINGS = {
    "figure_design": [
        "## 正确顺序", "## C 类：各问结果图合同", "## Figure Evidence 层级",
        "## Scientific Figure Synthesis Gate：从证据结构设计 Figure",
        "## Basic-form Challenge：检查当前表达是否遗漏必要证据",
        "## Composite Encoding Preference：按真实信息增益选择互补编码",
        "## Scientific Rendering Profiles：选定视觉结构后的专属科研表达",
        "## Figure Layout Gate：单图 / 1×2 / 2×2 动态判断",
        "## Figure Enhancement Gate：焦点—上下文信息增强", PUBLICATION_HEADING,
        "## 视觉注意力预算", "## 实表读取规则", "## 图题、配色与风格",
        "## Figure Portfolio Scientific Quality Gate", "## Missing Scientific Evidence Check",
        "## 分析图准入", "## 入文闭环",
    ],
    "figure_style": [
        "## 正确顺序", "### 视觉修改与语义修改分流", "## C 类：各问结果图合同",
        PUBLICATION_HEADING, "## 实表读取规则", "## 图题、配色与风格", "## 入文闭环",
    ],
    "mechanism": ["## 正确顺序", MECHANISM_HEADING, "## 入文闭环"],
    "review": REVIEW_FIGURE_HEADINGS,
}
MECHANISM_REVIEW_BRANCH = {
    "when": "本次审查包含机理、推导图，或其 draw.io 源文件、预览与入文批准。",
    "read": [f"{FIGURE}#A 类：机理与推导图", MECHANISM_QA],
}

WORD_REVIEW_LOAD = [
    "core/bootstrap.yaml", "core/hsk_core_policy.md", "core/writing_reasoning_contract.yaml",
    "packs/artifact/review.md", "templates/review/final_review_matrix.yaml",
    "packs/artifact/algorithm_flow.md", "packs/competition/cumcm.md", RUNTIME, PROTOCOL, OUTPUT,
    "core/workbook_schema.yaml", ADAPTER, "modules/06_review_delivery.md",
]

REVIEW_PROTOCOL_HEADINGS = [
    "## 2. 模板与写作职责",
    "## 3. 每问的四个功能槽",
    "## 4. Local Narrative Chain",
    "## 5. Paragraph Handoff Test",
    "## 6. 前置章节内容",
    "## 7. 模型建立",
    "## 8. 模型求解",
    "## 9. 求解结果、数值与术语",
    "## 10. 结果与验证的分层",
    "## 11. Result → Validation Bridge",
    "## 12. 跨问递进",
    "## 13. 图结果叙事",
    "## 14. 摘要",
    "## 15. 模型评价、逐问结论与附录",
    "## 16. 引用与正文语言",
]

EXPANSION = "relevant_stage_or_scope_expansion_requires_this_resource"
MODULAR_REVIEW = "current_shared_modular_latex_review"
# Each row names the specific reason a Word-only review may expand to this authority.
WORD_CONDITIONAL = [
    (RUNTIME, {}, EXPANSION),
    (PROTOCOL, {}, EXPANSION),
    (OUTPUT, {}, "current_delivery_scope_or_file_layout_requires_definition"),
    (ADAPTER, {}, EXPANSION),
    (PROTOCOL, {"headings": ["## 5A. Cross-File Chapter Handoff"]}, MODULAR_REVIEW),
    (MANIFEST, {"yaml_paths": ["paper_skeleton"]}, MODULAR_REVIEW),
    (RUNTIME, {"yaml_paths": ["per_question_writing_capability_preflight"]}, "current_shared_progressive_writing_review"),
    ("modules/05_latex_compile_quality.md", {"headings": ["## 终稿检查"]}, "final_latex_pdf_review"),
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
    """Apply the pinned reader to the candidate's verified bytes, independently of its plan."""
    raw = candidate.source(path)
    if not selectors:
        return [[1, len(raw.splitlines())]]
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
    return {"path": MATLAB_README, "selectors": {}, "origin": "skill", "resolution": "exact",
            "when": MATLAB_PLOT_API, "ranges": expected_ranges(reference, candidate, MATLAB_README, {})}


def expected_review_sequence(stages):
    """Apply only the two Figure review additions to a verified prior stage sequence."""
    expected = deepcopy(stages)
    required = {"draft_semantic_review", "final_review_and_delivery"}
    found = [stage["id"] for stage in expected if stage["id"] in required]
    if len(found) != len(required) or set(found) != required:
        raise ValueError("review stages are missing or duplicated")
    anchors = [f"{FIGURE}#{heading[3:]}" for heading in REVIEW_FIGURE_HEADINGS]
    publication = f"{FIGURE}#{PUBLICATION_HEADING[3:]}"
    prior = [anchor for anchor in anchors if anchor != publication]
    for stage in expected:
        if stage["id"] not in required:
            continue
        current = [item for item in stage["read_now"] if item.startswith(FIGURE + "#")]
        if current == prior:
            stage["read_now"].insert(stage["read_now"].index(f"{FIGURE}#图题、配色与风格"), publication)
        elif current != anchors:
            raise ValueError("review Figure source membership or order differs")
        branches = stage.setdefault("conditional_reads_before_relevant_passage", {})
        if MECHANISM_REVIEW in branches and branches[MECHANISM_REVIEW] != MECHANISM_REVIEW_BRANCH:
            raise ValueError("review mechanism condition differs")
        branches[MECHANISM_REVIEW] = deepcopy(MECHANISM_REVIEW_BRANCH)
    return expected
