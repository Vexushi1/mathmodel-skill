#!/usr/bin/env python3
"""Conservative prose/structure/BibTeX/framework audit for HSK LaTeX papers.

Severity follows writing governance:
- blocking: deterministic Hard failure;
- review_required: Default deviation requiring a reason;
- warning: Recommendation/style risk.

The audit never rewrites paper text and never infers mathematical correctness, formula
source validity, parameter optimality, theorem applicability, terminology equivalence,
physical/statistical accuracy from decimal places, model type from algorithm names,
or citation semantics.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import yaml

SCRIPT_DIR = Path(__file__).resolve().parent
CUMCM_TEMPLATE_MANIFEST = SCRIPT_DIR.parent / "templates/latex/cumcm/hsk/template_manifest.yaml"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from claim_tex import _active_command, _balanced_group, _mask_nonprose
from audit_v8_writing_surface import audit_text as audit_v8_surface_text, question_sections

SEVERITY_ORDER = {"pass": 0, "warning": 1, "review_required": 2, "blocking": 3}
QUESTION_SECTION_RE = re.compile(r"\\section\{问题[一二三四五六七八九十百0-9]+模型建立及求解\}")
SECTION_RE = re.compile(r"\\section\{([^{}]+)\}")
SUBSECTION_RE = re.compile(r"\\subsection\{([^{}]+)\}")
LABEL_COMMAND = re.compile(r"\\label\s*\{\s*([^\s{}]+)\s*\}")
NOTE_START = re.compile(r"\s*\[")
REFERENCE_COMMAND = re.compile(r"\\(?:ref|autoref|cref|Cref|eqref)(?![A-Za-z@])\*?")
CITATION_COMMAND = re.compile(r"\\(?:cite|citep|citet|parencite|textcite)(?![A-Za-z@])\*?")
NOCITE_ALL_RE = re.compile(r"\\nocite\s*\{\s*\*\s*\}")
STRONG_CLAIM_PATTERNS = {
    "global_optimum_wording": re.compile(r"全局最优"),
    "significance_wording": re.compile(r"显著(?:提高|降低|改善|优于|提升|下降)"),
    "strong_robustness_wording": re.compile(r"(?:鲁棒性|稳定性)(?:很强|很好|较强|较好)"),
    "proof_effectiveness_wording": re.compile(r"证明(?:了)?[^。；;]{0,40}?(?:模型|方案)[^。；;]{0,30}?(?:有效|最优)"),
}
PARAM_ASSIGN_RE = re.compile(
    r"(?:取|设置|设定|令)\s*(?:\\\([^\n]{0,60}?\\\)|[A-Za-z][A-Za-z0-9_{}^\\-]{0,30})\s*(?:=|为)\s*[-+]?\d+(?:\.\d+)?"
)
PARAM_EVIDENCE_HINT_RE = re.compile(r"题目|给定|规定|收敛|误差|稳定|验证|交叉验证|试验|敏感|置信|AIC|BIC|网格|步长|标准误|残差|依据|范围")
FORMULA_BLOCK_RE = re.compile(
    r"\\begin\{(?:equation|align|gather)\*?\}.*?\\end\{(?:equation|align|gather)\*?\}|\\\[.*?\\\]|\$\$.*?\$\$",
    flags=re.S,
)
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?%?")
BIB_ENTRY_RE = re.compile(r"(?ms)^\s*@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,")
ABSTRACT_ENV_RE = re.compile(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", flags=re.S)
FIGURE_ENV_RE = re.compile(r"\\begin\{figure\*?\}(.*?)\\end\{figure\*?\}", flags=re.S)
TABLE_ENV_RE = re.compile(r"\\begin\{table\*?\}(.*?)\\end\{table\*?\}", flags=re.S)
KEYWORD_COMMAND_RE = re.compile(r"\\keywords?(?![A-Za-z@])", flags=re.I)
KEYWORD_ENV_RE = re.compile(r"\\begin\s*\{(keywords?)\}(.*?)\\end\s*\{\1\}", flags=re.I | re.S)
DISPLAY_MATH_START = re.compile(
    r"\\begin\s*\{(?:displaymath|equation|align|alignat|flalign|gather|multline|eqnarray)\*?\}|\\\[|\$\$"
)
INLINE_MATH = re.compile(r"\\\(.*?\\\)|(?<!\\)\$(?!\$).*?(?<!\\)\$|\\begin\s*\{math\}.*?\\end\s*\{math\}", re.S)
FORMULA_OPERATOR = re.compile(r"[=<>≤≥≈≠]|\\(?:leq?|geq?|neq?|approx|sum|prod|int|[dt]?frac)(?![A-Za-z@])")


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    message: str
    evidence: str = ""


def _strip_comments(text: str) -> str:
    lines: list[str] = []
    for line in text.splitlines():
        out: list[str] = []
        escaped = False
        for char in line:
            if char == "%" and not escaped:
                break
            out.append(char)
            if char == "\\":
                escaped = not escaped
            else:
                escaped = False
        lines.append("".join(out))
    return "\n".join(lines)


def _document_body(text: str) -> str:
    text = _strip_comments(text)
    match = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", text, flags=re.S)
    return match.group(1) if match else text


def _remove_non_prose_blocks(text: str) -> str:
    result = text
    for env in (
        "verbatim", "lstlisting", "minted", "equation", "equation*", "align", "align*",
        "gather", "gather*", "table", "table*", "figure", "figure*",
    ):
        result = re.sub(
            rf"\\begin\{{{re.escape(env)}\}}.*?\\end\{{{re.escape(env)}\}}",
            "\n",
            result,
            flags=re.S,
        )
    result = re.sub(r"\\\[.*?\\\]", " ", result, flags=re.S)
    result = re.sub(r"\$\$.*?\$\$", " ", result, flags=re.S)
    result = re.sub(r"\$[^$]*\$", " ", result)
    return result


def _plain_paragraphs(body: str) -> list[str]:
    text = _remove_non_prose_blocks(body)
    text = re.sub(r"\\item(?![A-Za-z@])(?:\s*\[[^\]]*\])?",
                  lambda m: "\n\n" if _active_command(m.string, m.start()) else m.group(), text)
    text = re.sub(r"\\(?:section|subsection|subsubsection|paragraph)\*?\{[^{}]*\}", "\n\n", text)
    text = re.sub(r"\\(?:begin|end)\{[^{}]+\}", "\n", text)
    text = re.sub(r"\\(?:label|ref|autoref|cref|Cref|eqref|cite|citep|citet|parencite|textcite)\{[^{}]*\}", " ", text)
    text = re.sub(r"\\[A-Za-z@]+\*?(?:\[[^\]]*\])?", " ", text)
    text = text.replace("{", " ").replace("}", " ")
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
    return [p for p in paragraphs if len(p) >= 20]


def _main_text_before_appendix(body: str) -> str:
    # The caller has already removed LaTeX comments.
    marker = re.search(r"\\appendix(?![A-Za-z@])|\\begin\{appendices\}", body)
    return body[:marker.start()] if marker else body


def _section_content(body: str, title: str) -> str | None:
    marker = re.search(rf"\\section\{{{re.escape(title)}\}}", body)
    if not marker:
        return None
    tail = body[marker.end():]
    next_section = SECTION_RE.search(tail)
    return tail[: next_section.start()] if next_section else tail


def _subsection_content(text: str, title: str) -> str | None:
    marker = re.search(rf"\\subsection\{{{re.escape(title)}\}}", text)
    if not marker:
        return None
    tail = text[marker.end():]
    next_sub = re.search(r"\\subsection\{", tail)
    return tail[: next_sub.start()] if next_sub else tail


def _question_sections(body: str) -> Iterable[tuple[str, str]]:
    for title, content in question_sections(body):
        yield rf"\section{{{title}}}", content


def _formula_run_warning(main: str) -> Finding | None:
    matches = list(FORMULA_BLOCK_RE.finditer(main))
    if len(matches) < 3:
        return None
    run_start = 0
    for i in range(1, len(matches)):
        gap = main[matches[i - 1].end():matches[i].start()]
        gap_plain = re.sub(r"\\[A-Za-z@]+\*?(?:\[[^\]]*\])?(?:\{[^{}]*\})?", " ", gap)
        gap_plain = re.sub(r"\s+", "", gap_plain)
        if len(gap_plain) > 45:
            run_start = i
        if i - run_start + 1 >= 3:
            excerpt = re.sub(r"\s+", " ", main[matches[run_start].start():matches[i].end()])[:180]
            return Finding(
                "warning",
                "dense_formula_run",
                "连续多个展示公式之间解释文字很少；请人工确认核心关系的来源、关键推理和后续用途。",
                excerpt,
            )
    return None


def _key_positions(text: str, command: re.Pattern[str], *, notes: int = 0) -> dict[str, list[int]]:
    """Index literal command arguments in already masked TeX using source offsets."""
    positions: dict[str, list[int]] = {}
    for match in command.finditer(text):
        if not _active_command(text, match.start()):
            continue
        cursor = match.end()
        for _ in range(notes):
            # A closing bracket inside a braced note is literal TeX content.
            option = NOTE_START.match(text, cursor)
            if not option:
                break
            cursor = option.end()
            while cursor < len(text):
                if text[cursor] == "{" and _active_command(text, cursor):
                    group = _balanced_group(text, cursor, "{", "}")
                    if group is None:
                        cursor = len(text)
                        break
                    cursor = group[1] + 1
                    continue
                if text[cursor] == "]" and _active_command(text, cursor):
                    cursor += 1
                    break
                cursor += 1
        group = _balanced_group(text, cursor, "{", "}")
        if group is None:
            continue
        literal = text[group[0]:group[1]]
        if any(char in literal for char in "\\{}#"):
            continue  # The static audit cannot resolve computed keys.
        for item in literal.split(","):
            key = item.strip()
            if key:
                positions.setdefault(key, []).append(match.start())
    return positions


def _audit_cross_references(main: str) -> list[Finding]:
    findings: list[Finding] = []
    references = _key_positions(main, REFERENCE_COMMAND)
    labels: dict[str, list[int]] = {}
    for match in LABEL_COMMAND.finditer(main):
        if _active_command(main, match.start()):
            labels.setdefault(match.group(1), []).append(match.start())
    label_set = set(labels)
    for label in sorted(key for key, positions in labels.items() if len(positions) > 1):
        findings.append(Finding("blocking", "duplicate_label", f"正文存在重复 LaTeX label：{label}", label))
    for ref in sorted(set(references) - label_set):
        findings.append(Finding("blocking", "missing_ref_label", f"正文交叉引用指向不存在的 label：{ref}", ref))

    for label in sorted(label_set):
        refs = references.get(label, [])
        if not refs and (label.startswith(("fig:", "tab:", "eq:", "prop:", "thm:"))):
            findings.append(Finding("warning", "unreferenced_label", f"编号对象 {label} 未在正文显式引用；请确认该编号是否必要。", label))

    for label, positions in labels.items():
        ref_positions = references.get(label, [])
        if not label.startswith(("fig:", "tab:")) or not ref_positions:
            continue
        label_position = positions[0]
        first_ref = min(ref_positions)
        if first_ref > label_position + 800:
            findings.append(Finding("warning", "figure_table_first_reference_after_object", f"{label} 首次正文引用明显晚于图表出现位置；请确认图表是否先被说明再出现。", label))
        distance = min(abs(position - label_position) for position in ref_positions)
        if distance > 3000:
            findings.append(Finding("warning", "figure_table_reference_distance", f"{label} 与最近正文引用距离较大；请确认核心证据解释是否足够邻近。", f"{label}: {distance} chars"))
    return findings


def _audit_float_caption_positions(main: str) -> list[Finding]:
    findings: list[Finding] = []
    for env in FIGURE_ENV_RE.findall(main):
        caption = env.find("\\caption")
        graphic = env.find("\\includegraphics")
        if caption >= 0 and graphic >= 0 and caption < graphic:
            findings.append(Finding("review_required", "figure_caption_before_graphic", "检测到图题位于图片之前；默认图题应放在图下。", re.sub(r"\s+", " ", env)[:140]))
            break
    for env in TABLE_ENV_RE.findall(main):
        caption = env.find("\\caption")
        tabular = env.find("\\begin{tabular")
        if caption >= 0 and tabular >= 0 and caption > tabular:
            findings.append(Finding("review_required", "table_caption_after_tabular", "检测到表题位于表格主体之后；默认表题应放在表上。", re.sub(r"\s+", " ", env)[:140]))
            break
    return findings


ROADMAP_MARKER = re.compile(r"全题(?:技术|建模|求解)?路线|技术路线图|各问(?:的)?(?:关系|联系|衔接)图|(?:^|[^a-z])roadmap(?![a-z])", re.I)
GRAPHIC = re.compile(r"\\includegraphics\*?\s*(?:\[[^\]]*\]\s*)?\{([^{}]+)\}")


def _audit_problem_analysis(main: str) -> list[Finding]:
    """Only a full multi-question CUMCM paper defaults to a roadmap."""
    section = re.search(r"\\section\{问题分析\}", main)
    if not section:
        return []
    analysis = _section_content(main, "问题分析") or ""
    findings = []
    math_start = re.compile(
        r"\\(?:\[|\(|ensuremath\b|begin\s*\{(?:math|displaymath|equation|align|alignat|flalign|gather|multline|eqnarray)\*?\})|\$"
    )
    # Exclude graphic sizing, filenames and reference keys from plain-text tests.
    visible = GRAPHIC.sub("", analysis)
    visible = re.sub(r"\\(?:label|(?:auto|c|C|eq)?ref|cite[pt]?)\*?\s*(?:\[[^\]]*\]\s*){0,2}\{[^{}]*\}", "", visible)
    if (any(_active_command(analysis, m.start()) for m in math_start.finditer(analysis))
            or re.search(r"[=＝<>≤≥≈≠]|[A-Za-z][_^]\{?[A-Za-z0-9]", visible)):
        findings.append(Finding("review_required", "formula_in_problem_analysis", "问题分析和图题用自然语言说明方法与产出。"))

    figures = [m for m in FIGURE_ENV_RE.finditer(main) if _active_command(main, m.start())]
    roadmaps = [m for m in figures if ROADMAP_MARKER.search(m[1])]
    if not roadmaps:
        if len(QUESTION_SECTION_RE.findall(main)) > 1:
            findings.append(Finding("review_required", "solution_roadmap_missing", "请核对问题分析末尾的全题技术路线图。"))
        return findings

    figure = roadmaps[0]
    graphic = GRAPHIC.search(figure[1])
    if len(roadmaps) > 1 or (graphic and sum(
        graphic[1] in GRAPHIC.findall(m[1]) for m in figures
    ) > 1):
        findings.append(Finding("review_required", "solution_roadmap_duplicate", "全题技术路线图只保留一张。"))
    headings = list(SUBSECTION_RE.finditer(analysis))
    start = section.end() + (headings[-1].end() if headings else 0)
    end = section.end() + len(analysis)
    tail = re.sub(r"\\(?:FloatBarrier|clearpage|newpage|pagebreak)\b", "", main[figure.end():end])
    if figure.start() < start or figure.end() > end or tail.strip():
        findings.append(Finding("review_required", "solution_roadmap_position", "全题技术路线图放在末问分析后、模型假设前。"))
    else:
        labels = LABEL_COMMAND.findall(figure[1])
        refs = _key_positions(main[start:figure.start()], REFERENCE_COMMAND)
        if not any(key in refs for key in labels):
            findings.append(Finding("review_required", "solution_roadmap_intro", "末问分析后用一句话引出全题图并引用图号。"))
    if not graphic or not re.search(r"\\caption\s*(?:\[[^\]]*\]\s*)?\{\s*[^}\s]", figure[1]):
        findings.append(Finding("review_required", "solution_roadmap_incomplete", "核对全题图的导出件和图题。"))
    return findings


def _keyword_text(body: str) -> str | None:
    for match in KEYWORD_COMMAND_RE.finditer(body):
        if _active_command(body, match.start()):
            group = _balanced_group(body, match.end(), "{", "}")
            if group:
                return body[group[0]:group[1]]
    for match in KEYWORD_ENV_RE.finditer(body):
        if _active_command(body, match.start()):
            return match.group(2)
    return None


def _audit_abstract_and_keywords(body: str) -> list[Finding]:
    findings: list[Finding] = []
    match = ABSTRACT_ENV_RE.search(body)
    if match:
        abstract = match.group(1)
        if re.search(r"\\begin\{(?:figure|table)\*?\}|\\includegraphics", abstract):
            findings.append(Finding("review_required", "abstract_contains_figure_or_table", "摘要中检测到图或表；默认摘要只保留文本和高精度核心结果。"))
        if any(_active_command(abstract, m.start()) for m in DISPLAY_MATH_START.finditer(abstract)):
            findings.append(Finding("review_required", "abstract_contains_display_math", "摘要中检测到展示公式；如无特殊必要，移到正文。"))
        elif any(_active_command(abstract, m.start()) and FORMULA_OPERATOR.search(m.group())
                 for m in INLINE_MATH.finditer(abstract)):
            findings.append(Finding("review_required", "abstract_contains_inline_formula",
                                    "摘要中检测到行内关系式，请核对能否用结果或文字表达。"))

    keyword_text = _keyword_text(body)
    if keyword_text is not None:
        separated = re.sub(r"\\(?:quad|qquad)(?![A-Za-z@])", "；", keyword_text)
        plain = re.sub(r"\\[A-Za-z@]+\*?(?:\[[^\]]*\])?|[{}]", "", separated)
        items = [item.strip() for item in re.split(r"[，,；;、]", plain) if item.strip()]
        if not 3 <= len(items) <= 6:
            findings.append(Finding("review_required", "keyword_count", f"检测到关键词数量约为 {len(items)}；中文国赛默认 3--6 个。", ", ".join(items[:8])))
    return findings


def audit_bibliography(tex_text: str, bib_text: str | None) -> list[Finding]:
    findings: list[Finding] = []
    active, _ = _mask_nonprose(tex_text)
    cite_keys = set(_key_positions(active, CITATION_COMMAND, notes=2))
    if bib_text is None:
        if cite_keys:
            findings.append(Finding("blocking", "bibliography_missing", "正文存在 citation，但未提供可检查的 references.bib。"))
        return findings

    entries = [key.strip() for _, key in BIB_ENTRY_RE.findall(bib_text)]
    seen: set[str] = set()
    duplicate: set[str] = set()
    for key in entries:
        if key in seen:
            duplicate.add(key)
        seen.add(key)
    for key in sorted(duplicate):
        findings.append(Finding("blocking", "duplicate_bib_key", f"references.bib 存在重复 citation key：{key}", key))

    bib_keys = set(entries)
    for key in sorted(cite_keys - bib_keys):
        findings.append(Finding("blocking", "missing_bib_key", f"正文 citation key 在 references.bib 中不存在：{key}", key))

    unused = sorted(bib_keys - cite_keys)
    if unused:
        preview = ", ".join(unused[:10]) + (" ..." if len(unused) > 10 else "")
        findings.append(Finding("warning", "unused_bib_entries", f"检测到 {len(unused)} 个未在正文引用的 BibTeX 条目；请确认是否为必要保留。", preview))

    if any(_active_command(active, m.start()) for m in NOCITE_ALL_RE.finditer(active)):
        findings.append(Finding("warning", "nocite_all", "检测到 \\nocite{*}；正式论文应确认不是为了批量填充参考文献。"))
    return findings


def _framework_section(text: str, heading: str) -> str:
    start = text.find(heading)
    if start < 0:
        return ""
    tail = text[start + len(heading):]
    next_heading = re.search(r"\n#{1,4}\s+", tail)
    return tail[:next_heading.start()] if next_heading else tail


def _split_cell_list(value: str) -> list[str]:
    stripped = value.strip()
    if not stripped or stripped in {"—", "-", "无", "none", "None"}:
        return []
    return [item.strip() for item in re.split(r"[，,；;/]", stripped) if item.strip()]


def _markdown_rows(section: str, prefix_pattern: str) -> list[list[str]]:
    rows: list[list[str]] = []
    pattern = re.compile(prefix_pattern)
    for line in section.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and pattern.fullmatch(cells[0]):
            rows.append(cells)
    return rows


def _decimal_places(token: str) -> int | None:
    raw = token.rstrip("%")
    if "e" in raw.lower() or "." not in raw:
        return None
    return len(raw.split(".", 1)[1])


def _audit_terminology_from_framework(tex_text: str, framework_text: str) -> list[Finding]:
    findings: list[Finding] = []
    section = _framework_section(framework_text, "### Terminology Registry")
    rows = _markdown_rows(section, r"T[1-9][0-9]*")
    body = _remove_non_prose_blocks(_document_body(tex_text))
    alias_owner: dict[str, str] = {}
    for cells in rows:
        if len(cells) < 10:
            continue
        term_id, canonical = cells[0], cells[1]
        allowed = _split_cell_list(cells[4])
        discouraged = _split_cell_list(cells[5])
        confusable = _split_cell_list(cells[6])
        for alias in [*allowed, *discouraged]:
            prior = alias_owner.get(alias)
            if prior and prior != term_id:
                findings.append(Finding("blocking", "terminology_alias_collision", f"Terminology Registry 中别名“{alias}”映射到多个标准术语。", f"{prior}, {term_id}"))
            alias_owner[alias] = term_id
        for alias in discouraged:
            count = body.count(alias)
            if count:
                findings.append(Finding("warning", "discouraged_terminology_alias", f"正文出现 Terminology Registry 中不建议使用的别名“{alias}” {count} 次；请核对是否应统一为“{canonical}”。", term_id))
        for other in confusable:
            for match in re.finditer(re.escape(canonical), body):
                window = body[max(0, match.start() - 180): min(len(body), match.end() + 180)]
                if other and other in window:
                    findings.append(Finding("warning", "confusable_terms_nearby", f"易混术语“{canonical}”与“{other}”在局部同时出现；请确认定义、量纲和符号没有跨量混用。", term_id))
                    break
    return findings


def _audit_numeric_profile(tex_text: str, framework_text: str) -> list[Finding]:
    findings: list[Finding] = []
    section = _framework_section(framework_text, "### Numeric Profile")
    rows = _markdown_rows(section, r"N[1-9][0-9]*")
    body = _document_body(tex_text)
    abstract_match = ABSTRACT_ENV_RE.search(body)
    abstract = abstract_match.group(1) if abstract_match else ""
    plain_body = _remove_non_prose_blocks(body)
    plain_abstract = _remove_non_prose_blocks(abstract)
    for cells in rows:
        if len(cells) < 10:
            continue
        metric_id, metric, _, unit, display_form = cells[:5]
        expected_abstract = cells[5]
        expected_body = cells[6]
        expected_table = cells[7]
        basis = cells[9]
        expected = None
        match = re.search(r"\d+", expected_abstract)
        if match:
            expected = int(match.group(0))
        if expected is not None and metric:
            for metric_match in re.finditer(re.escape(metric), plain_abstract):
                window = plain_abstract[max(0, metric_match.start() - 120): min(len(plain_abstract), metric_match.end() + 120)]
                numbers = NUMBER_RE.findall(window)
                for token in numbers:
                    places = _decimal_places(token)
                    if places is not None and places < expected:
                        findings.append(Finding("warning", "numeric_precision_drift", f"摘要中“{metric}”附近数值的小数位少于 Numeric Profile 声明的 {expected} 位；若该数值就是核心答案，请恢复评分所需高精度。", f"{metric_id}: {token}; basis={basis}"))
                        break
                break
        if display_form == "percent" and metric and metric in plain_body:
            index = plain_body.find(metric)
            window = plain_body[max(0, index - 100): min(len(plain_body), index + len(metric) + 100)]
            tokens = NUMBER_RE.findall(window)
            if tokens and not any(token.endswith("%") for token in tokens):
                findings.append(Finding("warning", "percent_representation_drift", f"“{metric}”在 Numeric Profile 中声明为 percent，但邻近正文未检测到百分号；请确认是否误用比例值。", metric_id))
        if unit and unit not in {"—", "-", "无"}:
            compact_pattern = re.compile(rf"\d(?:\.\d+)?{re.escape(unit)}\b")
            match = compact_pattern.search(plain_body)
            if match:
                findings.append(Finding("warning", "unit_spacing", f"检测到数值与登记单位“{unit}”直接相连；请按项目单位格式检查是否需要空格。", match.group(0)))
        _ = expected_body, expected_table
    return findings


def _audit_headline_claims(framework_text: str) -> list[Finding]:
    """Compare declared claims within one question; never infer proof from prose."""
    headings = list(re.finditer(r"(?m)^(#{1,6})\s+(.+)$", framework_text))
    findings: list[Finding] = []
    questions = []
    for index, heading in enumerate(headings):
        if not re.match(r"(?:Q\d+\b|问题[一二三四五六七八九十0-9]+)", heading.group(2)):
            continue
        end = next((h.start() for h in headings[index + 1:]
                    if len(h.group(1)) <= len(heading.group(1))), len(framework_text))
        questions.append((heading.group(2), framework_text[heading.end():end]))
    for question, block in questions or [(None, framework_text)]:
        levels = re.findall(r"(?m)^\s*-?\s*Headline Claim Evidence Level[：:]\s*`?([A-Z_]+)`?\s*$", block)
        if "HEURISTIC" not in levels:
            continue
        claims = re.findall(r"(?m)^\s*-?\s*(?:Headline Claim Scope|可入文答案(?:表述)?|当前主张|当前结论|结论)[：:]\s*(.+)$", block)
        for answer in re.findall(r"(?ms)^\*\*可入文答案表述\*\*[ \t]*\n(.*?)(?=^\*\*|^#{1,6}\s|\Z)", block):
            claims.extend(line.strip() for line in answer.splitlines()
                          if line.strip() and not line.lstrip().startswith("用两至四句记录"))
        for claim in claims:
            for sentence in re.split(r"[。；;\n]", claim.strip("` ")):
                if "全局最优" not in sentence:
                    continue
                # Only an unambiguous, directly declared assertion is a Hard conflict.
                # Conditional, quoted or otherwise qualified language needs semantic review.
                negative = r"(?:不声称|不能声称|未证明|不保证|不宣称|未声称|尚未证明)(?:达到|为|是)?全局最优(?:解)?"
                if sentence.count("全局最优") == 1 and re.search(r"(?:^|[，,:：])\s*(?:本(?:文|问|方案|结果)\s*)?" + negative + r"$", sentence.strip()):
                    continue
                positive = re.fullmatch(r"(?:本(?:文|问|方案|结果)[，,:： ]*)?(?:(?:已)?证明(?:了)?(?:达到|为|是)?|已证|达到|保证|得到|获得|为|是)?全局最优(?:解)?", sentence.strip())
                # A legacy flat record with exactly one level/claim is one explicit scope.
                scoped = question is not None or (not headings and len(claims) == 1)
                blocking = scoped and len(levels) == 1 and positive is not None
                findings.append(Finding(
                    "blocking" if blocking else "review_required",
                    "heuristic_global_optimum_scope_conflict" if blocking else "heuristic_claim_scope_review",
                    "本问 HEURISTIC 与同一已声明的全局最优主张冲突。" if blocking else
                    "本问 HEURISTIC 的声明涉及全局最优，但限定、引用或证据作用域需人工核对；机器不据此判定数学冲突。",
                    f"{question or '<未确定小问作用域>'}: {sentence.strip()}",
                ))
    return findings


def _audit_writing_status_from_framework(framework_text: str) -> list[Finding]:
    findings: list[Finding] = []
    objective_pending = re.findall(r"优化目标摘要闭合：`?(pending|review_required)`?", framework_text)
    if objective_pending:
        findings.append(Finding(
            "review_required",
            "optimization_abstract_objective_pending",
            "模型论文框架中仍有优化类小问的摘要 objective 口径未闭合；正式摘要前应明确‘优化什么’。",
            f"{len(objective_pending)} unresolved entry/entries",
        ))

    granularity_pending = re.findall(r"小节颗粒度：`?(review_required)`?", framework_text)
    if granularity_pending:
        findings.append(Finding(
            "review_required",
            "framework_subsection_granularity_pending",
            "模型论文框架仍标记问题章节小节颗粒度需复核；请确认是否存在同一论证链被机械拆分。",
            f"{len(granularity_pending)} entry/entries",
        ))

    findings.extend(_audit_headline_claims(framework_text))
    return findings


def audit_framework_consistency(tex_text: str, framework_text: str | None) -> list[Finding]:
    if not framework_text:
        return []
    findings = _audit_terminology_from_framework(tex_text, framework_text)
    findings.extend(_audit_numeric_profile(tex_text, framework_text))
    findings.extend(_audit_writing_status_from_framework(framework_text))
    return findings


def _audit_cumcm_heading_structure(main: str, body: str) -> list[Finding]:
    """Review recognizable CUMCM papers without gating unrelated contest templates."""
    question_numbers = [
        match.group(1) for match in re.finditer(
            r"\\section\{问题([一二三四五六七八九十百0-9]+)模型建立及求解\}", main
        )
    ]
    analysis = _section_content(main, "问题分析")
    if analysis is None and not question_numbers:
        return []
    manifest_path = CUMCM_TEMPLATE_MANIFEST
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    slots = {s["id"]: s for s in manifest["paper_skeleton"]["ordered_slots"]}
    findings: list[Finding] = []

    if analysis is not None and question_numbers:
        pattern = slots["problem_analysis"]["heading_structure"]["title_pattern"]
        expected = [pattern.replace("{N}", n) for n in question_numbers]
        observed = re.findall(r"\\subsection\*?\{([^{}]+)\}", analysis)
        if observed != expected:
            findings.append(Finding(
                "review_required", "cumcm_problem_analysis_heading_mismatch",
                "问题分析的二级标题须与实际问题章节一一对应，名称与顺序按 CUMCM Manifest。",
                f"expected={expected}; observed={observed}",
            ))

    boundary = re.search(r"\\appendix(?![A-Za-z@])|\\begin\{appendices\}", body)
    if boundary:
        appendix = body[boundary.start():]
        spec = slots["appendix"]["heading_structure"]
        parent_titles = re.findall(r"\\section\*?\{([^{}]+)\}", appendix)
        item_matches = list(re.finditer(r"\\subsection\*?\{([^{}]+)\}", appendix))
        item_titles = [m.group(1) for m in item_matches]
        expected_items = [
            spec["child_title_pattern"].replace("{letter}", chr(ord("A") + i))
            for i in range(len(item_titles))
        ]
        if parent_titles != [spec["parent_title"]]:
            findings.append(Finding(
                "review_required", "cumcm_appendix_parent_heading",
                "附录必须只有一个一级总标题，附录条目不能分别作为一级标题。",
                str(parent_titles),
            ))
        if not item_titles or item_titles != expected_items:
            findings.append(Finding(
                "review_required", "cumcm_appendix_child_headings",
                "附录条目须为连续的 A/B/C 二级标题，不可跳号、错序或使用三级标题。",
                str(item_titles),
            ))
        for i, item in enumerate(item_matches):
            end = item_matches[i + 1].start() if i + 1 < len(item_matches) else len(appendix)
            content = appendix[item.end():end]
            content = re.sub(r"\\end\{appendices\}|\\label\{[^{}]+\}", "", content).strip()
            if not content:
                findings.append(Finding(
                    "review_required", "cumcm_empty_appendix_item",
                    "附录条目缺少真实材料，不能仅生成空标题。", item.group(1),
                ))
    return findings


def _audit_cumcm_template_structure(main: str) -> list[Finding]:
    """Check the authored headings against the bundled CUMCM skeleton."""
    template_manifest = CUMCM_TEMPLATE_MANIFEST
    manifest = yaml.safe_load(template_manifest.read_text(encoding="utf-8")) or {}
    slots = manifest.get("paper_skeleton", {}).get("ordered_slots", [])
    section_re = re.compile(r"\\section\*?\s*(?:\[[^\]]*\]\s*)?\{([^{}]+)\}")
    declared: dict[str, list[str]] = {}
    for slot in slots:
        source = slot.get("source")
        if not isinstance(source, str) or not source.endswith(".tex"):
            continue
        source_path = template_manifest.parent / source
        if not source_path.is_file():
            continue
        active, _ = _mask_nonprose(source_path.read_text(encoding="utf-8-sig"))
        declared[slot["id"]] = section_re.findall(_document_body(active))
    expected = {title for titles in declared.values() for title in titles}
    if not expected:
        return []
    active_main, _ = _mask_nonprose(main)
    observed = section_re.findall(active_main)
    findings: list[Finding] = []
    if "结论" in observed and "结论" not in expected:
        findings.append(Finding("review_required", "standalone_conclusion",
                                "一级结论章不在实际采用的模板结构中，请按该模板复核。"))
    if declared.get("assumptions") == ["模型假设"] and declared.get("symbols") == ["符号说明"]:
        if "模型假设与符号说明" in observed and "模型假设与符号说明" not in expected:
            findings.append(Finding("review_required", "merged_assumption_symbol_section",
                                    "实际采用的模板将模型假设与符号说明分为两章，请按该模板复核。"))
    return findings


def audit_text(text: str, *, template_manifest: Path | None = None) -> list[Finding]:
    body = _document_body(text)
    main = _main_text_before_appendix(body)
    active_body, _ = _mask_nonprose(text)
    active_body = _document_body(active_body)
    active_main = _main_text_before_appendix(active_body)
    findings: list[Finding] = []
    findings.extend(_audit_cumcm_heading_structure(main, body))
    if template_manifest is not None:
        findings.extend(_audit_cumcm_template_structure(main))

    findings.extend(_audit_cross_references(active_body))
    findings.extend(_audit_float_caption_positions(main))
    findings.extend(_audit_abstract_and_keywords(active_body))

    if re.search(r"(?:^|[\s；;。])(?:H|A)\d+[\.、：:]", _remove_non_prose_blocks(main), flags=re.M):
        findings.append(Finding("warning", "visible_assumption_contract_id", "正文出现 H1/A1 等内部合同编号，请确认是否误把内部标识带入终稿。"))

    restatement = _section_content(main, "问题重述")
    if restatement is not None:
        if "\\subsection{问题背景}" not in restatement:
            findings.append(Finding("review_required", "missing_problem_background", "中文国赛默认“问题重述”包含“问题背景”；特殊结构需说明理由。"))
        if "\\subsection{问题提出}" not in restatement:
            findings.append(Finding("review_required", "missing_problem_statement", "中文国赛默认“问题重述”包含“问题提出”；特殊结构需说明理由。"))
        if "\\subsection{问题要求}" in restatement:
            findings.append(Finding("review_required", "legacy_problem_requirement", "中文国赛默认使用“问题提出”而非“问题要求”；若沿用当届模板请说明。"))
        background = _subsection_content(restatement, "问题背景")
        if background is not None:
            bg_paragraphs = _plain_paragraphs(background)
            if len(bg_paragraphs) >= 2 and re.search(r"全文|后文|章节|依次|本文结构|文章结构", bg_paragraphs[1]):
                findings.append(Finding("warning", "background_management_paragraph", "问题背景后段出现较多文章结构管理信息；请确认该段仍在收束研究对象。", bg_paragraphs[1][:120]))

    findings.extend(_audit_problem_analysis(active_main))

    question_count = 0
    for heading, content in _question_sections(active_main):
        question_count += 1
        subsection_titles = SUBSECTION_RE.findall(content)
        split_markers = sum(
            any(key in title for key in ("决策变量", "目标函数", "约束条件", "约束", "核心模型汇总"))
            for title in subsection_titles
        )
        if split_markers >= 3:
            findings.append(Finding(
                "warning",
                "possible_mechanical_model_subsection_split",
                f"{heading} 的变量/目标/约束/核心模型汇总被拆为多个二级标题；请确认是否应在‘模型建立’中连续表达。",
                " / ".join(subsection_titles),
            ))
        if subsection_titles and not any("结果" in title for title in subsection_titles):
            findings.append(Finding("warning", "missing_solution_result_section", f"{heading} 未检测到标题中含“结果”的二级小节，请确认结果是否已在当前问形成清晰、可引用的证据闭环。", heading))
    if QUESTION_SECTION_RE.search(active_main) and question_count == 0:
        findings.append(Finding("warning", "question_section_parse", "检测到问题模型章节但未能完成逐问结构解析。"))

    references = _key_positions(active_main, REFERENCE_COMMAND)
    for match in LABEL_COMMAND.finditer(active_main):
        label = match.group(1)
        if (_active_command(active_main, match.start()) and label.startswith(("fig:", "tab:"))
                and label not in references):
            kind = "图" if label.startswith("fig:") else "表"
            findings.append(Finding("warning", "unreferenced_figure_table", f"正文{kind}标签 {label} 没有显式交叉引用；核心图表应在邻近正文中解释。", label))

    formula_finding = _formula_run_warning(main)
    if formula_finding:
        findings.append(formula_finding)

    prose_main = _remove_non_prose_blocks(main)
    for code, pattern in STRONG_CLAIM_PATTERNS.items():
        match = pattern.search(prose_main)
        if match:
            findings.append(Finding(
                "warning",
                code,
                "检测到高强度主张措辞；机器不据此判断错误，请对照 Claim Evidence Level、检验范围和实际证据决定是否保留或降级。",
                match.group(0),
            ))

    for match in PARAM_ASSIGN_RE.finditer(main):
        left = max(0, match.start() - 180)
        right = min(len(main), match.end() + 180)
        context = _remove_non_prose_blocks(main[left:right])
        if not PARAM_EVIDENCE_HINT_RE.search(context):
            findings.append(Finding("warning", "numeric_parameter_evidence", "检测到疑似直接指定数值参数，但邻近正文未出现题面来源、收敛/误差/验证等依据。", re.sub(r"\s+", " ", match.group(0))[:100]))
            break

    for item in audit_v8_surface_text(main):
        findings.append(Finding(item.severity, item.code, item.message, item.evidence))

    return findings


def audit_file(
    path: Path,
    *,
    bib_path: Path | None = None,
    framework_path: Path | None = None,
) -> list[Finding]:
    text = path.read_text(encoding="utf-8-sig", errors="strict")
    findings = audit_text(text)
    from audit_latex_project import _adopted_template_manifest, discover_tex_graph, flatten_tex

    main_file = path.resolve()
    files, graph_findings = discover_tex_graph(main_file)
    template_manifest = _adopted_template_manifest(main_file, files)
    if any(item.severity == "blocking" for item in graph_findings):
        if template_manifest is not None:
            findings.extend(graph_findings)
    elif template_manifest is not None or len(files) > 1:
        assembled = flatten_tex(main_file, files)
        main = _main_text_before_appendix(_document_body(assembled))
        if template_manifest is not None:
            findings.extend(_audit_cumcm_template_structure(main))
        if len(files) > 1:
            # A figure or chapter in a separate file is only visible in the assembled paper.
            findings = [f for f in findings if f.code != "formula_in_problem_analysis"
                        and not f.code.startswith("solution_roadmap_")]
            findings.extend(_audit_problem_analysis(_mask_nonprose(main)[0]))

    bib_text = None
    if bib_path is not None:
        if bib_path.is_file():
            bib_text = bib_path.read_text(encoding="utf-8-sig", errors="strict")
        else:
            bib_text = None
    elif (path.parent / "references.bib").is_file():
        bib_text = (path.parent / "references.bib").read_text(encoding="utf-8-sig", errors="strict")
    findings.extend(audit_bibliography(text, bib_text))

    framework_text = None
    if framework_path is not None and framework_path.is_file():
        framework_text = framework_path.read_text(encoding="utf-8-sig", errors="strict")
    findings.extend(audit_framework_consistency(text, framework_text))
    return findings


def overall_status(findings: Iterable[Finding]) -> str:
    status = "pass"
    for finding in findings:
        if SEVERITY_ORDER[finding.severity] > SEVERITY_ORDER[status]:
            status = finding.severity
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit final LaTeX prose, structure, BibTeX and registered paper semantics.")
    parser.add_argument("tex", type=Path, help="LaTeX main file to audit")
    parser.add_argument("--bib", type=Path, help="Optional references.bib path; defaults to tex directory/references.bib when present")
    parser.add_argument("--framework", type=Path, help="Optional 模型论文框架.md for Terminology/Numeric Profile/writing-status checks")
    parser.add_argument("--strict", action="store_true", help="Return exit code 1 for blocking or review_required findings")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    args = parser.parse_args()

    if not args.tex.is_file():
        raise SystemExit(f"LaTeX file not found: {args.tex}")

    findings = audit_file(args.tex, bib_path=args.bib, framework_path=args.framework)
    status = overall_status(findings)

    if args.json:
        print(json.dumps({"status": status, "findings": [asdict(item) for item in findings]}, ensure_ascii=False, indent=2))
    else:
        print(f"Paper prose audit: {status}")
        for item in findings:
            suffix = f" | {item.evidence}" if item.evidence else ""
            print(f"- [{item.severity}] {item.code}: {item.message}{suffix}")

    return 1 if args.strict and status in {"blocking", "review_required"} else 0


if __name__ == "__main__":
    raise SystemExit(main())
