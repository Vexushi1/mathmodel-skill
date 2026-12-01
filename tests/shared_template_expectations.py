"""Business expectations for the shared starter and a Word-only, read-only review."""
from __future__ import annotations

import yaml

from g1a_current_behavior import LOADER, read_coverage, sha256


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

EXPANSION = "relevant_stage_or_scope_expansion_requires_this_resource"
MODULAR_REVIEW = "current_shared_modular_latex_review"
# Each row names the specific reason a Word-only review may expand to this authority.
WORD_CONDITIONAL = [
    (RUNTIME, {}, EXPANSION),
    (PROTOCOL, {}, EXPANSION),
    (OUTPUT, {}, "current_delivery_scope_or_file_layout_requires_definition"),
    (ADAPTER, {}, EXPANSION),
    (PROTOCOL, {"headings": ["## 5A. Cross-File Chapter Handoff"]}, MODULAR_REVIEW),
    (PROTOCOL, {"headings": ["### 13.0 CUMCM 图表的正文落点：先论证职责，后图型"]}, "current_cumcm_review"),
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


def word_review_expected(old_rows, reference, candidate):
    """Return the entire expected conditional projection using independently checked Git sources."""
    expected = []
    for path, selectors, when in WORD_CONDITIONAL:
        coverage = "whole_file"
        if selectors:
            if path == ADAPTER:
                # This adapter's introduction changed to describe the common template.
                # Read its introduction and entire target up to the next sibling heading.
                raw = candidate.source(path)
                heading = selectors["headings"][0].encode()
                first = raw.index(b"\n## ") + 1
                if raw.count(b"\n" + heading + b"\n") != 1:
                    raise ValueError("shared adapter target heading is missing or ambiguous")
                start = raw.index(b"\n" + heading + b"\n") + 1
                stop = raw.find(b"\n## ", start + len(heading))
                coverage = sha256(raw[:first] + raw[start:stop + 1 if stop >= 0 else len(raw)])
            else:
                rows = [r for r in old_rows if r["path"] == path and r["selectors"] == selectors]
                if len(rows) != 1:
                    raise ValueError(f"reference lacks a unique accepted selection: {path}")
                coverage = read_coverage(rows[0], reference.source(path))
        expected.append({"path": path, "selectors": selectors, "origin": "skill", "resolution": "exact",
                         "when": when, "ranges": coverage})
    return expected
