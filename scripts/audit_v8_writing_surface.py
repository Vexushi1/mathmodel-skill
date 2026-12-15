#!/usr/bin/env python3
"""Locate manuscript passages that merit a closer reading."""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import yaml

ROOT = Path(__file__).resolve().parents[1]
PATTERN_PATH = ROOT / "config" / "prose_audit_patterns.yaml"
QUESTION_SECTION_RE = re.compile(r"\\section\{(问题[一二三四五六七八九十百0-9]+模型建立及求解)\}")
CHAPTER_BOUNDARY = re.compile(
    r"\\(?:section\b|appendix\b|bibliography\b|printbibliography\b|begin\s*\{(?:thebibliography|appendices)\})"
)
SUBSECTION_RE = re.compile(r"\\subsection\*?\s*\{([^{}]+)\}")


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    message: str
    evidence: str = ""


def load_policy(path: Path = PATTERN_PATH) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def strip_comments_and_blocks(text: str) -> str:
    lines = []
    for line in text.splitlines():
        out = []
        escaped = False
        for char in line:
            if char == "%" and not escaped:
                break
            out.append(char)
            escaped = char == "\\" and not escaped
            if char != "\\":
                escaped = False
        lines.append("".join(out))
    prose = "\n".join(lines)
    for env in ("verbatim", "lstlisting", "minted", "equation", "equation*", "align", "align*", "gather", "gather*"):
        prose = re.sub(
            rf"\\begin\{{{re.escape(env)}\}}.*?\\end\{{{re.escape(env)}\}}",
            " ", prose, flags=re.S,
        )
    prose = re.sub(r"\\\[.*?\\\]|\$\$.*?\$\$|\$[^$]*\$", " ", prose, flags=re.S)
    return prose


def plain_paragraphs(text: str) -> list[str]:
    prose = strip_comments_and_blocks(text)
    prose = re.sub(r"\\(?:section|subsection|subsubsection|paragraph)\*?\{[^{}]*\}", "\n\n", prose)
    prose = re.sub(r"(?<!\\)\\item(?![A-Za-z@])(?:\s*\[[^]\n]*\])?", "\n\n", prose)
    prose = re.sub(r"\\(?:label|ref|eqref|cite|citep|citet|parencite|textcite)\*?(?:\[[^\]]*\])?\{[^{}]*\}", " ", prose)
    prose = re.sub(r"\\[A-Za-z@]+\*?(?:\[[^\]]*\])?", " ", prose)
    return [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", prose) if p.strip()]


def question_sections(text: str) -> list[tuple[str, str]]:
    sections = []
    for match in QUESTION_SECTION_RE.finditer(text):
        end = CHAPTER_BOUNDARY.search(text, match.end())
        sections.append((match.group(1), text[match.end():end.start() if end else None]))
    return sections


def subsection_blocks(text: str) -> list[tuple[str, str]]:
    matches = list(SUBSECTION_RE.finditer(text))
    blocks = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        blocks.append((match.group(1), text[match.end():end]))
    return blocks


def _term_present(term: str, prose: str) -> bool:
    if not term.isascii():
        return term in prose
    token = rf"(?<![A-Za-z0-9_]){re.escape(term)}(?![A-Za-z0-9_])"
    if term not in {"support", "modify", "reject", "accepted", "stale"}:
        return bool(re.search(token, prose))
    # A bare state in Chinese text, a table cell or a status assignment is actionable.
    for match in re.finditer(token, prose):
        left, right = prose[max(0, match.start()-48):match.start()], prose[match.end():match.end()+48]
        if re.search(r"(?i)(?:status|state|disposition|claim|状态|处置|判定|记录|标记|结论)\s*(?:为|是|[:：=])?\s*$", left):
            return True
        if not (re.search(r"[a-zA-Z][ \t-]+$", left) or re.match(r"[ \t-]+[a-zA-Z]", right)):
            return True
    return False


def audit_workflow_vocabulary(text: str, policy: dict) -> list[Finding]:
    settings = policy.get("workflow_vocabulary", {}) or {}
    prose = strip_comments_and_blocks(text)
    findings = []
    for term in settings.get("terms", []):
        if term and _term_present(term, prose):
            findings.append(Finding(
                settings.get("severity", "warning"),
                "workflow_vocabulary_leak",
                settings.get("message", "正文出现内部项目治理词。"),
                term,
            ))
    return findings


def audit_decorative_quotes(text: str, policy: dict) -> list[Finding]:
    settings = policy.get("decorative_chinese_quotes", {}) or {}
    threshold = int(settings.get("min_occurrences", 3))
    findings = []
    for paragraph in plain_paragraphs(text):
        count = len(re.findall(r"“[^”\n]{1,24}”", paragraph))
        if count >= threshold:
            findings.append(Finding(
                settings.get("severity", "warning"),
                "decorative_quote_density",
                "同一段普通概念使用中文引号较密；请人工确认是否属于必要引语、正式名称或题面原文。",
                paragraph[:180],
            ))
    return findings


def audit_concept_chains(text: str, policy: dict) -> list[Finding]:
    settings = policy.get("concept_chain", {}) or {}
    min_links = int(settings.get("min_links", 3))
    findings = []
    # Require short Chinese/Latin concept tokens on both sides. Numeric ranges and equations are excluded.
    token = r"[A-Za-z\u4e00-\u9fff][A-Za-z0-9\u4e00-\u9fff]{0,12}"
    chain = re.compile(rf"{token}(?:\s*[-–—]\s*{token}){{{min_links},}}")
    for paragraph in plain_paragraphs(text):
        match = chain.search(paragraph)
        if match:
            findings.append(Finding(
                settings.get("severity", "warning"),
                "concept_chain_density",
                "检测到较长概念连接符链；请确认它是否只是标签化包装，必要时改成自然句子关系。",
                match.group(0)[:180],
            ))
    return findings


def audit_result_validation_bridge(text: str, policy: dict) -> list[Finding]:
    settings = policy.get("narrative_jump", {}) or {}
    findings = []
    bridge = re.compile(
        r"影响|扰动|风险|稳定|可靠|边界|灵敏|敏感|验证|检验|一致性|误差|不确定|"
        r"是否|能否|何时|多大|何种条件|多少|[?？]|还能|仍能|会否"
    )
    prose = strip_comments_and_blocks(text)
    for heading, body in question_sections(prose) or [("", prose)]:
        result = None
        for title, content in subsection_blocks(body):
            if re.search("敏感性|灵敏度|鲁棒性|稳定性|验证|检验", title):
                if result is not None:
                    gap = " ".join(plain_paragraphs(result))
                    if not bridge.search(gap):
                        findings.append(Finding(
                            settings.get("severity", "review_required"),
                            "result_validation_bridge_risk",
                            "请核对结果段是否指出下一节要检验的具体问题。",
                            f"{heading}/{title}: {gap[:180]}",
                        ))
                result = None
            elif re.search("求解结果|结果分析|主要结果|计算结果", title):
                result = content
    return findings


def audit_question_stage_order(text: str, policy: dict) -> list[Finding]:
    settings = policy.get("question_stage_order", {}) or {}
    ordered_roles = list(settings.get("ordered_roles", ["model", "solve", "result", "validate"]))
    rank = {role: index for index, role in enumerate(ordered_roles)}
    markers = settings.get("markers", {}) or {}
    findings = []
    for heading, body in question_sections(strip_comments_and_blocks(text)):
        observed = []
        for title, _ in subsection_blocks(body):
            role = None
            # Validation titles often contain the word “result”, so classify the more specific role first.
            for candidate in ("validate", "result", "solve", "model"):
                if any(str(marker) in title for marker in markers.get(candidate, [])):
                    role = candidate
                    break
            if role in rank:
                observed.append((rank[role], role, title))
        if len(observed) < 2:
            continue
        for previous, current in zip(observed, observed[1:]):
            if current[0] < previous[0]:
                findings.append(Finding(
                    settings.get("severity", "review_required"),
                    "question_stage_order_risk",
                    "问题章节中可确定识别的 MODEL/SOLVE/RESULT/VALIDATE 功能次序发生倒置；请按真实数学依赖人工复核。",
                    f"{heading}: {previous[2]} -> {current[2]}",
                ))
                break
    return findings


def solution_steps(text: str, policy: dict) -> list[dict]:
    """Count only level-three headings followed by prose inside the solution."""
    roles = policy["question_stage_order"]["markers"]
    skip = [*roles["result"], *roles["validate"]]
    steps = []
    for heading, body in question_sections(strip_comments_and_blocks(text)):
        for title, content in subsection_blocks(body):
            if any(x in title for x in skip) or not any(x in title for x in roles["solve"]):
                continue
            titles, empty = [], []
            parts = re.split(r"\\subsubsection\*?\s*(?:\[[^]]*\]\s*)?\{([^{}]*)\}", content)
            for label, fragment in zip(parts[1::2], parts[2::2]):
                paragraph = re.split(r"\\(?:sub)?paragraph\*?\s*\{", fragment, maxsplit=1)[0]
                paragraph = re.sub(r"\\(?:begin|end|includegraphics)\*?(?:\[[^]]*\])?\{[^{}]*\}", "", paragraph)
                visible = " ".join(plain_paragraphs(paragraph))
                target = titles if label.strip() and re.search(r"[^\W_]", visible) else empty
                target.append(label.strip())
            steps.append({"question": heading, "section": title, "titles": titles, "empty": empty})
    return steps


def audit_solver_entry(text: str, policy: dict) -> list[Finding]:
    settings = policy.get("solver_entry", {}) or {}
    subsection_markers = [str(item) for item in settings.get("subsection_markers", [])]
    algorithm_markers = [str(item) for item in settings.get("algorithm_markers", [])]
    structure_hints = [str(item) for item in settings.get("structure_hints", [])]
    findings = []
    roles = policy.get("question_stage_order", {}).get("markers", {})
    other_markers = [item for role in ("result", "validate") for item in roles.get(role, [])]
    for heading, body in question_sections(strip_comments_and_blocks(text)):
        for title, content in subsection_blocks(body):
            if any(marker in title for marker in other_markers) or not any(marker in title for marker in subsection_markers):
                continue
            paragraphs = plain_paragraphs(content)
            if not paragraphs:
                continue
            first = paragraphs[0]
            direct_algorithm_opening = any(_term_present(marker.lower(), first.lower()) for marker in algorithm_markers)
            direct_algorithm_opening = direct_algorithm_opening or bool(
                re.match(r"^(?:本文|本问|该模型|我们)?(?:采用|使用|选用).{0,24}(?:算法|求解器|法)", first)
            )
            has_structure = any(hint in first for hint in structure_hints)
            if direct_algorithm_opening and not has_structure:
                findings.append(Finding(
                    settings.get("severity", "review_required"),
                    "solver_first_narrative",
                    "求解小节首段直接进入算法，但未明显交代当前模型结构、计算困难或搜索对象；请人工复核 solver 入口。",
                    f"{heading}/{title}: {first[:160]}",
                ))
    return findings


def audit_text(text: str, policy: dict | None = None) -> list[Finding]:
    policy = policy or load_policy()
    findings = []
    findings.extend(audit_workflow_vocabulary(text, policy))
    findings.extend(audit_decorative_quotes(text, policy))
    findings.extend(audit_concept_chains(text, policy))
    findings.extend(audit_result_validation_bridge(text, policy))
    findings.extend(audit_question_stage_order(text, policy))
    findings.extend(audit_solver_entry(text, policy))
    if "question_stage_order" in policy:
        for row in solution_steps(text, policy):
            if row["empty"]:
                findings.append(Finding("review_required", "empty_solution_step",
                                        "求解小节缺少正文，请补写计算过程或合并标题。",
                                        row["question"] + " / " + "、".join(row["empty"])))
    return findings


def overall_status(findings: Iterable[Finding]) -> str:
    order = {"pass": 0, "warning": 1, "review_required": 2, "blocking": 3}
    level = max((order.get(item.severity, 1) for item in findings), default=0)
    return {value: key for key, value in order.items()}[level]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("tex", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    text = args.tex.read_text(encoding="utf-8")
    findings = audit_text(text)
    payload = {
        "status": overall_status(findings),
        "findings": [asdict(item) for item in findings],
        "solution_steps": solution_steps(text, load_policy()),
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(payload["status"])
        for item in findings:
            print(f"[{item.severity}] {item.code}: {item.message} :: {item.evidence}")
    return 1 if payload["status"] in {"review_required", "blocking"} else 0


if __name__ == "__main__":
    raise SystemExit(main())
