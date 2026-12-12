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
    ("## 判断问题轻重", ENTRY),
    ("## 对照原题和本问证据", CONTENT),
    ("## 复核建模推导与算法", CONTENT),
    ("## 核对章节与行文", CONTENT),
    ("## 核对术语与精度并判断结论强度", CONTENT),
    ("## 核对图表和真实结果", CONTENT),
    ("## 核对引用", CONTENT),
    ("## 核对本次成品", FINAL),
    ("## 记录覆盖与交付结论", FINAL),
    ("## 安排返修", ENTRY),
    ("## 判断能否交付", ENTRY),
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
