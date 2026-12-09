#!/usr/bin/env python3
"""Audit a modular LaTeX project and persist formal source/framework attestation."""
from __future__ import annotations

import paper_policy as PAPER
import argparse
import json
import re
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import yaml

from audit_paper_prose import (
    CUMCM_TEMPLATE_MANIFEST, Finding, audit_bibliography,
    audit_framework_consistency, audit_text, overall_status,
)
from claim_consumption import formal_figure_gate, formal_text_gate
from claim_tex import _active_command, _mask_nonprose
from latex_delivery import formal_assembly_issues, require_paper_write, sha256_file, source_bundle_snapshot
from project_transaction import ProjectTransactionError

INCLUDE_RE = re.compile(r"\\(?:input|include)\s*\{([^{}]+)\}")
FORBIDDEN_CHILD_RE = re.compile(r"\\documentclass|\\begin\s*\{document\}|\\end\s*\{document\}")
PAPER_FRAGMENT_HEADING = "### Paper Fragment Dependency Map"
DOCUMENT_BODY_RE = re.compile(r"\\begin\s*\{document\}(.*?)\\end\s*\{document\}", re.S)
DEEP_FORMAL_HEADING_RE = re.compile(
    r"\\(?P<command>paragraph|subparagraph)\*?\s*(?:\[[^\]]*\]\s*)?\{(?P<title>[^{}]*)\}"
)


def _claim_gate(main_file: Path) -> tuple[str, dict]:
    project = _project_root_for_main(main_file)
    state_path = project / "state/project_state.yaml"
    state = {}
    try:
        state = yaml.safe_load(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
        framework = state.get("paper_framework") if isinstance(state, dict) else None
        policy = framework.get("claim_consumption_policy") if isinstance(framework, dict) else None
    except (OSError, UnicodeError, yaml.YAMLError):
        policy = None  # The live gate reports the malformed State as a failure.
    pair = ((policy.get("protocol_version"), policy.get("mode"))
            if isinstance(policy, dict) else None)
    if pair in PAPER.SELECTED_FORMATS or PAPER.current_project(state):
        from claim_consumption import formal_paper_gate

        gate = formal_paper_gate(project)
        paper_source = policy.get("paper_source") if isinstance(policy, dict) else None
        entrypoint = (paper_source.get("entrypoint")
                      if isinstance(paper_source, dict) else None)
        carrier_format = (paper_source.get("format")
                          if isinstance(paper_source, dict) else None)
        selected = (project / str(entrypoint)).resolve() if entrypoint else None
        if carrier_format != "latex" or selected != main_file.resolve():
            gate = dict(gate)
            gate["status"] = "failed"
            gate["issues"] = list(gate.get("issues", [])) + [
                "LaTeX审计入口必须等于1.5.0 paper_source选择的LaTeX入口"
            ]
        return "figure", gate
    figure_mode = isinstance(policy, dict) and (
        policy.get("protocol_version") in {"1.3.0", "1.4.0"}
        or policy.get("mode") == "enforce_latex_text_and_figure_chain"
    )
    if figure_mode:
        return "figure", formal_figure_gate(project, tex_main=main_file)
    return "text", formal_text_gate(project, tex_main=main_file)


def _project_root_for_main(main_file: Path) -> Path:
    """Find the project that owns a selected source under final_latex."""
    resolved = main_file.resolve()
    for candidate in resolved.parents:
        if ((candidate / "state/project_state.yaml").is_file()
                and resolved.is_relative_to(candidate / "final_latex")):
            return candidate
    return resolved.parent.parent if resolved.parent.name == "final_latex" else resolved.parent


def _claim_gate_findings(kind: str, gate: dict) -> list[Finding]:
    if gate['status'] != 'failed':
        return []
    details = '; '.join(gate['issues'][:8]) or f'B2 formal {kind} gate failed'
    return [Finding('blocking', f'b2_claim_{kind}_gate_failed', details)]


def _figure_snapshot_options(project: Path, gate: dict) -> dict:
    if gate['status'] != 'passed':
        raise ValueError('B2 formal Figure gate did not pass')
    return {
        'project_root': project,
        'allowed_external_graphics': {
            row['image_token']: project / row['image_path']
            for row in gate['figure_graphic_bindings']
        },
    }


def executable_tex(text: str) -> str:
    return _mask_nonprose(text)[0]


def audit_formal_heading_depth(flattened: str) -> list[Finding]:
    """Reject explicit active LaTeX sectioning below semantic level 3.

    The flattened source already excludes comments and verbatim-like environments. We
    inspect only the active document body so preamble macro definitions and class/style
    declarations are not mistaken for generated paper headings. Custom sectioning macros
    remain a semantic review concern rather than something guessed from their names.
    """
    match = DOCUMENT_BODY_RE.search(flattened)
    body = match.group(1) if match else flattened
    findings: list[Finding] = []
    for heading in DEEP_FORMAL_HEADING_RE.finditer(body):
        command = heading.group("command")
        title = re.sub(r"\s+", " ", heading.group("title")).strip() or "<empty>"
        findings.append(Finding(
            "blocking",
            "formal_heading_depth_exceeds_three",
            "正式论文章节最多三级；活动正文不得使用 paragraph/subparagraph 作为更深正式标题。",
            f"\\{command}{{{title}}}",
        ))
    return findings


def resolve_include(project_root: Path, target: str) -> Path | None:
    raw = Path(target.strip())
    if raw.suffix == "":
        raw = raw.with_suffix(".tex")
    if raw.is_absolute():
        return None
    candidate = (project_root / raw).resolve()
    try:
        candidate.relative_to(project_root)
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def discover_tex_graph(main_file: Path) -> tuple[list[Path], list[Finding]]:
    root = main_file.parent.resolve()
    visited: set[Path] = set()
    stack: list[Path] = []
    order: list[Path] = []
    findings: list[Finding] = []

    def walk(path: Path) -> None:
        resolved = path.resolve()
        if resolved in stack:
            cycle = " -> ".join(item.relative_to(root).as_posix() for item in [*stack, resolved])
            findings.append(Finding("blocking", "latex_include_cycle", f"检测到 LaTeX include 循环：{cycle}", cycle))
            return
        if resolved in visited:
            relative = resolved.relative_to(root).as_posix()
            findings.append(Finding(
                "review_required",
                "latex_fragment_reincluded",
                "同一 LaTeX fragment 被重复 input/include；请确认不是重复正文。",
                relative,
            ))
            return
        if not resolved.is_file():
            findings.append(Finding("blocking", "latex_source_missing", f"LaTeX 源文件不存在：{resolved}"))
            return
        visited.add(resolved)
        stack.append(resolved)
        order.append(resolved)
        text = resolved.read_text(encoding="utf-8-sig", errors="strict")
        code = executable_tex(text)
        if resolved != main_file.resolve() and FORBIDDEN_CHILD_RE.search(code):
            relative = resolved.relative_to(root).as_posix()
            findings.append(Finding(
                "blocking",
                "latex_child_declares_document",
                f"子文件 {relative} 不得声明 documentclass/document 环境。",
                relative,
            ))
        for match in INCLUDE_RE.finditer(code):
            if not _active_command(code, match.start()):
                continue
            target = match.group(1)
            child = resolve_include(root, target)
            if child is None:
                relative = resolved.relative_to(root).as_posix()
                evidence = f"{relative} -> {target}"
                findings.append(Finding(
                    "blocking",
                    "latex_include_missing",
                    f"{relative} 引用了不存在或越出工程根目录的文件：{target}",
                    evidence,
                ))
                continue
            walk(child)
        stack.pop()

    walk(main_file.resolve())
    return order, findings


def flatten_tex(main_file: Path, files: list[Path], *, preserve_source: bool = False) -> str:
    root = main_file.parent.resolve()
    cache = {
        path.resolve(): path.read_text(encoding="utf-8-sig", errors="strict")
        for path in files
    }
    stack: list[Path] = []

    def expand(path: Path) -> str:
        resolved = path.resolve()
        if resolved in stack:
            return ""
        stack.append(resolved)
        text = cache.get(resolved, "")
        active = executable_tex(text)
        cursor = 0
        chunks: list[str] = []
        for match in INCLUDE_RE.finditer(active):
            if not _active_command(active, match.start()):
                continue
            chunks.append(text[cursor:match.start()])
            child = resolve_include(root, match.group(1))
            if child is not None and child.resolve() in cache:
                chunks.append("\n" + expand(child) + "\n")
            cursor = match.end()
        chunks.append(text[cursor:])
        stack.pop()
        return "".join(chunks)

    source = expand(main_file.resolve())
    return source if preserve_source else executable_tex(source)


def _framework_section(text: str, heading: str) -> str:
    start = text.find(heading)
    if start < 0:
        return ""
    tail = text[start + len(heading):]
    next_heading = re.search(r"\n#{1,4}\s+", tail)
    return tail[:next_heading.start()] if next_heading else tail


def _parse_markdown_table(section: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in section.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if not cells or all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
            continue
        rows.append(cells)
    return rows


def audit_paper_fragment_sources(
    *,
    framework_path: Path,
    project_root: Path,
    active_tex_files: list[Path],
) -> list[Finding]:
    findings: list[Finding] = []
    text = framework_path.read_text(encoding="utf-8-sig", errors="strict")
    section = _framework_section(text, PAPER_FRAGMENT_HEADING)
    rows = _parse_markdown_table(section)
    if len(rows) < 2:
        return findings
    header = rows[0]
    source_index = next((i for i, item in enumerate(header) if "LaTeX" in item and "源码" in item), None)
    status_index = next((i for i, item in enumerate(header) if item == "状态"), None)
    id_index = next((i for i, item in enumerate(header) if "Fragment ID" in item), 0)
    if source_index is None:
        return findings
    active = {path.resolve() for path in active_tex_files}
    for cells in rows[1:]:
        if source_index >= len(cells):
            continue
        fragment_id = cells[id_index] if id_index < len(cells) else "<unknown>"
        status = cells[status_index] if status_index is not None and status_index < len(cells) else ""
        raw = cells[source_index].strip()
        if not raw or raw in {"—", "-", "无", "none", "None"}:
            continue
        candidate = (project_root / raw).resolve()
        try:
            candidate.relative_to(project_root)
        except ValueError:
            findings.append(Finding("blocking", "paper_fragment_source_outside_project", f"{fragment_id} 的 source_file 越出项目根目录：{raw}", raw))
            continue
        if candidate.suffix.lower() != ".tex" or not raw.replace("\\", "/").startswith("final_latex/"):
            findings.append(Finding("blocking", "paper_fragment_source_invalid", f"{fragment_id} 的 source_file 必须位于 final_latex/ 且为 .tex：{raw}", raw))
            continue
        if status == "current":
            if not candidate.is_file():
                findings.append(Finding("blocking", "paper_fragment_source_missing", f"current fragment {fragment_id} 指向不存在的 LaTeX 文件：{raw}", raw))
            elif candidate not in active:
                findings.append(Finding("blocking", "paper_fragment_source_not_in_active_graph", f"current fragment {fragment_id} 的源码未进入当前 main.tex include graph：{raw}", raw))
    return findings



def audit_cumcm_2026_compliance(main_file: Path, flattened: str) -> list[Finding]:
    """Check edition-scoped official structure; never infer actual AI/program use.

    Project-free canonical template smoke is not a contestant submission.
    Evidence of program completeness and external supporting ZIP belongs to
    existing final-delivery and submission validators.
    """
    project = _project_root_for_main(main_file)
    state_path = project / "state/project_state.yaml"
    if not state_path.is_file():
        return []
    try:
        state = yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        return [Finding("blocking", "cumcm_2026_state_unreadable", str(exc))]
    record = state.get("project") if isinstance(state, dict) else None
    if not isinstance(record, dict) or str(record.get("competition", "")).strip().lower() not in {
            "cumcm", "国赛", "全国大学生数学建模竞赛"}:
        return []

    year = str(record.get("competition_edition") or "").strip()
    if not year:
        # Unlabelled legacy projects remain readable and are not assigned a
        # fabricated edition. Absence is not evidence of 2026 compliance;
        # official package admission must require an explicit verified edition.
        return []
    if year != "2026":
        return []  # Historical/other editions require their own verified rules.

    rules_path = Path(__file__).resolve().parents[1] / "config/competition_profiles.yaml"
    try:
        rules = (yaml.safe_load(rules_path.read_text(encoding="utf-8"))
                 ["profiles"]["cumcm"]["edition_rules"])
    except (OSError, UnicodeError, yaml.YAMLError, KeyError, TypeError) as exc:
        return [Finding("blocking", "cumcm_2026_rules_missing", str(exc))]
    if (str(rules.get("edition")) != year or rules.get("verification_status") != "verified"
            or not rules.get("verified_at") or not rules.get("source")
            or not rules.get("ai_rule_source")):
        return [Finding("blocking", "cumcm_2026_rules_unverified",
                        "2026 CUMCM 官方格式和 AI 规则未核验或项目届次不匹配。")]

    listing_offsets: list[int] = []
    flattened, _ = _mask_nonprose(flattened, listing_material=listing_offsets)
    document = DOCUMENT_BODY_RE.search(flattened)
    if document:
        listing_offsets = [offset - document.start(1) for offset in listing_offsets]
        flattened = document.group(1)
    findings: list[Finding] = []
    ai_heading = r"\section*{AI工具使用声明}"
    reference = r"\printbibliography"
    appendix_heading = r"\section*{附录}"
    appendix_begin = r"\begin{appendices}"
    appendix_end = r"\end{appendices}"
    if flattened.count(ai_heading) != 1 or reference not in flattened:
        findings.append(Finding("blocking", "cumcm_2026_ai_missing",
                                "2026 CUMCM 论文必须有且只有一个 AI工具使用声明，且位于参考文献之前。"))
    else:
        position = flattened.index(ai_heading)
        bibliography = flattened.index(reference)
        if position >= bibliography:
            findings.append(Finding("blocking", "cumcm_2026_ai_order",
                                    "AI工具使用声明必须出现在参考文献之前。"))
        else:
            text = re.sub(r"\s+", "", flattened[position + len(ai_heading):bibliography])
            no_use = "本参赛队在竞赛过程中未使用任何AI工具。" in text
            used = re.search(
                r"本参赛队在竞赛过程中使用了AI工具，主要用于(.+?)，详细使用情况见支撑材料。",
                text,
            )
            placeholder = any(token in text for token in ("【待填写", "【据实填写", "〖", "TODO", "待确认"))
            if placeholder or no_use == bool(used):
                findings.append(Finding("blocking", "cumcm_2026_ai_unfilled_or_conflicting",
                                        "必须由参赛队据实填写官方 AI 声明两种文本之一，不能提交占位或相互矛盾的声明。"))
    if (flattened.count(appendix_begin) != 1
            or flattened.count(appendix_end) != 1
            or flattened.count(appendix_heading) != 1
            or reference not in flattened
            or flattened.index(appendix_begin) <= flattened.index(reference)
            or not (flattened.index(appendix_begin) < flattened.index(appendix_heading)
                    < flattened.index(appendix_end))):
        findings.append(Finding("blocking", "cumcm_2026_appendix_missing_or_order",
                                "2026 CUMCM 必须在参考文献后保留一级附录和相应实际内容。"))
    else:
        body_start = flattened.index(appendix_heading) + len(appendix_heading)
        body_end = flattened.index(appendix_end)
        body = flattened[body_start:body_end]
        if any(token in body for token in ("【待填写", "TODO", "【据实填写")):
            findings.append(Finding("blocking", "cumcm_2026_appendix_unfilled",
                                    "附录尚有维护占位；必须填入真实材料和完整源程序或官方无材料说明。"))
        # A standalone "附录" section may carry the official no-material statements.
        nonstructural = re.sub(
            r"\\(?:begin|end)\{appendices\}|\\(?:subsection|section)\*?\{[^{}]+\}",
            "", body,
        ).strip()
        listing_material = any(body_start <= offset < body_end for offset in listing_offsets)
        if not nonstructural and not listing_material:
            findings.append(Finding("blocking", "cumcm_2026_appendix_empty",
                                    "附录不得仅包含标题；无程序或无支撑材料时须明确书面说明。"))
    return findings


def _adopted_template_manifest(main_file: Path, files: list[Path]) -> Path | None:
    """Locate the CUMCM reference for a paper or a recognizable assembly."""
    root = main_file.parent
    canonical = CUMCM_TEMPLATE_MANIFEST
    if (root / "template_manifest.yaml").is_file():
        return canonical
    manifest = yaml.safe_load(canonical.read_text(encoding="utf-8")) or {}
    slots = {slot["id"]: slot for slot in manifest["paper_skeleton"]["ordered_slots"]}
    active = set(path.resolve() for path in files)
    identifying = ("problem_statement", "problem_analysis")
    if not all((root / slots[key]["source"]).resolve() in active for key in identifying):
        return None
    pattern = slots["question_sections"]["source_pattern"]
    if not any(path.resolve() in active for path in root.glob(pattern)):
        return None
    return canonical


def audit_project(
    main_file: Path,
    *,
    bib_path: Path | None = None,
    framework_path: Path | None = None,
    require_framework: bool = False,
    formal: bool = True,
) -> list[Finding]:
    main_file = main_file.resolve()
    project_root = main_file.parent.resolve()
    files, findings = discover_tex_graph(main_file)
    if any(item.severity == "blocking" for item in findings):
        return findings

    source = flatten_tex(main_file, files, preserve_source=True)
    flattened = executable_tex(source)
    if formal:
        findings.extend(audit_cumcm_2026_compliance(main_file, source))
    findings.extend(audit_formal_heading_depth(flattened))
    findings.extend(audit_text(flattened, template_manifest=_adopted_template_manifest(main_file, files)))

    effective_bib = bib_path
    if effective_bib is None and (project_root / "references.bib").is_file():
        effective_bib = project_root / "references.bib"
    bib_text = effective_bib.read_text(encoding="utf-8-sig", errors="strict") if effective_bib and effective_bib.is_file() else None
    findings.extend(audit_bibliography(flattened, bib_text))
    if formal:
        try:
            assembly_issues = formal_assembly_issues(main_file)
        except ValueError as exc:
            assembly_issues = [str(exc)]
        findings.extend(Finding("blocking", "latex_formal_assembly_incomplete", issue) for issue in assembly_issues)

    explicit_framework_missing = framework_path is not None and not framework_path.is_file()
    required_framework_missing = require_framework and framework_path is None
    if explicit_framework_missing or required_framework_missing:
        detail = str(framework_path) if framework_path is not None else "<未提供>"
        findings.append(Finding(
            "blocking",
            "latex_framework_missing",
            f"正式 LaTeX 审计要求可读取的当前 模型论文框架.md：{detail}",
            detail,
        ))
    framework_text = None
    if framework_path is not None and framework_path.is_file():
        framework_text = framework_path.read_text(encoding="utf-8-sig", errors="strict")
        findings.extend(audit_paper_fragment_sources(
            framework_path=framework_path,
            project_root=project_root.parent if project_root.name == "final_latex" else project_root,
            active_tex_files=files,
        ))
    findings.extend(audit_framework_consistency(flattened, framework_text))

    all_tex = sorted(project_root.rglob("*.tex"))
    active = {path.resolve() for path in files}
    for path in all_tex:
        if path.resolve() in active:
            continue
        if any(part.startswith(".") for part in path.relative_to(project_root).parts):
            continue
        relative = path.relative_to(project_root).as_posix()
        findings.append(Finding("warning", "latex_orphan_fragment", f"LaTeX 工程中存在未被 main.tex 引用的 .tex 文件：{relative}", relative))
    if formal:
        kind, gate = _claim_gate(main_file)
        findings.extend(_claim_gate_findings(kind, gate))
    return findings


def write_audit_report(
    *,
    main_file: Path,
    findings: list[Finding],
    framework_path: Path | None = None,
    bib_path: Path | None = None,
    report_path: Path | None = None,
    mode: str = "formal",
) -> dict[str, object]:
    """Persist an audit attestation, including a failed report for invalid source graphs."""
    destination = report_path if report_path is not None else main_file.parent / "latex_audit_report.yaml"
    require_paper_write(main_file, template_smoke=mode == "template_smoke", report_path=destination)
    main_file = main_file.resolve()
    project = main_file.parent.resolve()
    findings = [item for item in findings if mode == "formal" or item.code != "latex_formal_assembly_incomplete"]
    if mode == "formal" and not any(item.code == "latex_formal_assembly_incomplete" for item in findings):
        try:
            findings.extend(Finding("blocking", "latex_formal_assembly_incomplete", issue)
                            for issue in formal_assembly_issues(main_file))
        except ValueError as exc:
            findings.append(Finding("blocking", "latex_formal_assembly_incomplete", str(exc)))
    claim_kind, claim_gate = _claim_gate(main_file) if mode == "formal" else ("text", None)
    if claim_gate is not None and not any(item.code == f'b2_claim_{claim_kind}_gate_failed' for item in findings):
        findings.extend(_claim_gate_findings(claim_kind, claim_gate))
    snapshot_error: str | None = None
    try:
        options = _figure_snapshot_options(_project_root_for_main(main_file), claim_gate) if claim_kind == "figure" else {}
        snapshot = source_bundle_snapshot(main_file, bib_path=bib_path, **options)
    except Exception as exc:  # noqa: BLE001 - persistence must survive malformed source graphs
        snapshot_error = str(exc)
        snapshot = {
            "source_bundle_sha256": None,
            "source_files": [],
            "source_file_count": 0,
        }
    framework_hash = sha256_file(framework_path) if framework_path is not None and framework_path.is_file() else None
    highest_severity = overall_status(findings)
    rejected = (
        highest_severity == "blocking"
        or (mode == "formal" and highest_severity == "review_required")
        or snapshot_error is not None
    )
    report = {
        "audit_schema_version": "2.0.0" if claim_kind == "figure" else "1.0.0",
        "status": "failed" if rejected else "passed",
        "highest_severity": highest_severity,
        "mode": mode,
        "main": main_file.relative_to(project).as_posix(),
        **snapshot,
        "source_snapshot_error": snapshot_error,
        "framework": str(framework_path) if framework_path is not None else None,
        "framework_sha256": framework_hash,
        **({f'claim_{claim_kind}_gate': {key: claim_gate[key] for key in
                                ('status', 'policy_protocol_version', 'mode', 'carrier_format',
                                 'human_semantic_coverage', 'observed_sources', 'issues',
                                 'figure_image_paths', 'figure_graphic_bindings')
                                if key in claim_gate}}
           if claim_gate is not None and claim_gate['status'] != 'not_applicable' else {}),
        "findings": [asdict(item) for item in findings],
        "audited_at": datetime.now(timezone.utc).isoformat(),
    }
    destination = destination.resolve()
    destination.write_text(yaml.safe_dump(report, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit a modular LaTeX project and delegate combined prose checks to audit_paper_prose.py."
    )
    parser.add_argument("tex", type=Path, help="LaTeX main file to audit")
    parser.add_argument("--bib", type=Path, help="Optional references.bib path; defaults to main directory/references.bib")
    parser.add_argument("--framework", type=Path, help="Optional 模型论文框架.md for Terminology/Numeric Profile checks")
    parser.add_argument("--require-framework", action="store_true", help="Block when the framework file is missing")
    parser.add_argument("--report", type=Path, help="Write YAML audit attestation; defaults to final_latex/latex_audit_report.yaml when --write-report is used")
    parser.add_argument("--write-report", action="store_true", help="Persist latex_audit_report.yaml next to the main file")
    parser.add_argument("--mode", choices=["formal", "template_smoke"], default="formal")
    parser.add_argument("--strict", action="store_true", help="Return exit code 1 for blocking or review_required findings")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    args = parser.parse_args()

    if args.report is not None or args.write_report:
        try:
            require_paper_write(args.tex, template_smoke=args.mode == "template_smoke", report_path=args.report)
        except ProjectTransactionError as exc:
            raise SystemExit(str(exc)) from exc

    if not args.tex.is_file():
        raise SystemExit(f"LaTeX main file not found: {args.tex}")

    findings = audit_project(
        args.tex,
        bib_path=args.bib,
        framework_path=args.framework,
        require_framework=args.require_framework,
        formal=args.mode == "formal",
    )
    status = overall_status(findings)
    report: dict[str, object] | None = None
    if args.report is not None or args.write_report:
        report = write_audit_report(
            main_file=args.tex,
            findings=findings,
            framework_path=args.framework,
            bib_path=args.bib,
            report_path=args.report,
            mode=args.mode,
        )
    if args.json:
        print(json.dumps({"status": status, "findings": [asdict(item) for item in findings]}, ensure_ascii=False, indent=2))
    else:
        print(f"LaTeX project audit: {status}")
        for item in findings:
            suffix = f" | {item.evidence}" if item.evidence else ""
            print(f"- [{item.severity}] {item.code}: {item.message}{suffix}")

    strict_failed = status in {"blocking", "review_required"}
    if report is not None and str(report.get("status", "")).lower() != "passed":
        strict_failed = True
    return 1 if args.strict and strict_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
