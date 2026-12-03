"""Business expectations for the shared starter and a Word-only, read-only review."""
from __future__ import annotations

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
