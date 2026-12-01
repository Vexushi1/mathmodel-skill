"""Read current review sources and check their declared business ownership."""
from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ENTRY = "modules/06_review_delivery.md"
CONTENT = "modules/06_review/content_review.md"
FINAL = "modules/06_review/final_delivery.md"
CANONICAL_PATHS = (ENTRY, CONTENT, FINAL)
# Independent expectations: each business section has one current owner.
# Runtime dispatch remains in core/module_manifest.yaml.
SECTION_SOURCES = (
    ("## 一、评审分级", ENTRY),
    ("## 二、题意、框架与局部 stale 审查", CONTENT),
    ("## 三、公式、模型角色、算法、命题与数值证据审查", CONTENT),
    ("## 四、Terminology、Numeric Style 与 Claim Strength 审查", CONTENT),
    ("## 五、Title Claim、正文结构与 Paragraph Necessity", CONTENT),
    ("## 六、深化分析、图表与结果证据审查", CONTENT),
    ("## 七、Citation Evidence 与参考文献审查", CONTENT),
    ("## 八、编译、复现与提交包", FINAL),
    ("## 九、Final Submission Compliance & Evidence Sweep", FINAL),
    ("## 十、返修优先级", ENTRY),
    ("## 十一、Blocking 条件", ENTRY),
)


def split_sections(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Split real H2 sections without treating fenced examples as headings."""
    lines = text.splitlines(keepends=True)
    boundaries = []
    fence = None
    for number, line in enumerate(lines):
        stripped = line.strip()
        mark = re.match(r"^(`{3,}|~{3,})", stripped)
        if mark:
            token = mark.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and not stripped[len(token):].strip():
                fence = None
            continue
        if fence is None and re.match(r"^##\s+", line):
            boundaries.append((number, line.rstrip("\r\n")))
    if not boundaries:
        raise ValueError("review source has no top-level business sections")
    sections = []
    for index, (start, heading) in enumerate(boundaries):
        stop = boundaries[index + 1][0] if index + 1 < len(boundaries) else len(lines)
        sections.append((heading, "".join(lines[start:stop])))
    return "".join(lines[:boundaries[0][0]]), sections


def review_text(root: Path = ROOT) -> str:
    """Read the entire current entry plus both leaves, including navigation."""
    return "\n".join((root / path).read_text(encoding="utf-8") for path in CANONICAL_PATHS) + "\n"
