#!/usr/bin/env python3
"""Preflight the supplied PDFs. Visual page review stays in the final review matrix."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath
from xml.parsers.expat import ExpatError

import yaml
from pypdf import PdfReader, Transformation
from pypdf.errors import PyPdfError
from pypdf.generic import ContentStream

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import latex_delivery as latex
from audit_latex_project import cumcm_ai_use

PROFILES = ROOT / "config/competition_profiles.yaml"
READ_ERRORS = (OSError, ValueError, TypeError, KeyError, IndexError, RecursionError,
               RuntimeError, OverflowError, AttributeError, PyPdfError, yaml.YAMLError, zipfile.BadZipFile, ExpatError)
PAINT = {b"Do", b"INLINE IMAGE", b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"sh"}


def _compact(text):
    return re.sub(r"\s+", "", text)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _reader(data):
    reader = PdfReader(io.BytesIO(data), strict=True)
    if reader.is_encrypted or not reader.pages:
        raise ValueError("PDF 已加密或没有页面")
    return reader


def _painted(page):
    content = page.get_contents()
    return content is not None and any(op in PAINT for _, op in content.operations)


def _image_bounds(page, check):
    """Resolve each Do in the resource scope of its own content stream."""
    def compose(values, parent):
        return Transformation(tuple(map(float, values))).transform(parent)

    def visit(content, resources, matrix, parents):
        stack = []
        objects = resources.get_object().get("/XObject") if resources else None
        for args, op in content.operations:
            if op == b"q":
                stack.append(matrix)
            elif op == b"Q":
                matrix = stack.pop()
            elif op == b"cm":
                matrix = compose(args, matrix)
            elif op in (b"Do", b"INLINE IMAGE"):
                if op == b"Do":
                    obj = objects.get_object()[args[0]]
                    if obj.get("/Subtype") == "/Form":
                        if id(obj) in parents:
                            raise ValueError("循环嵌套的 PDF 表单")
                        local = obj.get("/Resources", resources)
                        transform = compose(obj.get("/Matrix", (1, 0, 0, 1, 0, 0)), matrix)
                        visit(ContentStream(obj, page.pdf), local, transform, parents | {id(obj)})
                        continue
                    if obj.get("/Subtype") != "/Image":
                        continue
                for x in (0, 1):
                    for y in (0, 1):
                        check(x, y, matrix.ctm)

    content = page.get_contents()
    if content is not None:
        visit(content, page.get("/Resources"), Transformation(), set())


def _read_page(page, flag):
    left, bottom, right, top = map(float, page.cropbox)
    media = tuple(map(float, page.mediabox))
    if not (all(math.isfinite(n) for n in (*media, left, bottom, right, top))
            and media[0] <= left < right <= media[2] and media[1] <= bottom < top <= media[3]):
        flag("invalid_page_box", "裁切框或纸张范围异常")
    outside = False

    def check(x, y, matrix):
        nonlocal outside
        a, b, c, d, e, f = matrix
        px, py = x*a + y*c + e, x*b + y*d + f
        if not (left - 1 <= px <= right + 1 and bottom - 1 <= py <= top + 1):
            outside = True

    def text_position(text, cm, tm, font, size):
        if text.strip():
            check(tm[4], tm[5], cm)

    text = page.extract_text(visitor_text=text_position)
    try:
        _image_bounds(page, check)
    except READ_ERRORS:
        flag("image_unreadable", "无法核对图片边界，需查看原页")
    if outside:
        flag("outside_crop", "核对超出裁切框的文字起点或图片边界")
    if not text.strip() or _compact(text).isdigit():
        if _painted(page):
            flag("graphical_page", "本页仅抽取到图形，需查看原页")
        else:
            flag("blank_page", "核对疑似空白页或仅有页码的页面")
    return _compact(text)


def _source_digest(main, pdf, observed):
    """Exclude only the CUMCM preface switch from verified active source files."""
    main = main.resolve()
    report = yaml.safe_load((main.parent / "compile_report.yaml").read_bytes())
    issues = latex.verify_compile_report(project=main.parent, main=main, pdf=pdf.resolve(), report=report)
    if issues:
        raise ValueError(issues[0])
    if report["pdf_sha256"] != observed["sha256"] or report["log_sha256"] != observed.get("log_sha256"):
        raise ValueError("本次预查的 PDF 或日志与编译记录不符")
    files = {row["path"]: row["sha256"] for row in report["source_files"]}
    raw = main.read_text(encoding="utf-8-sig").encode("utf-8")
    name = main.relative_to(latex._project_root_for_main(main)).as_posix()
    if files.pop(name, None) != _sha(raw):
        raise ValueError("未找到本次编译的主文件")
    shared = re.sub(rb"(?m)^([ \t]*\\documentclass)\[withoutpreface\](?=\{cumcmthesis\})",
                    rb"\1", raw, count=1)
    return _sha(shared + b"\0" + json.dumps(files, sort_keys=True).encode())


def _metadata(reader, identities, flag):
    fields = reader.metadata or {}
    identity_keys = [k for k in ("/Author", "/LastModifiedBy", "/Company") if str(fields.get(k) or "").strip()]
    metadata = [str(fields)]
    try:
        xmp = reader.xmp_metadata
        if xmp:
            metadata.extend(str(v) for v in (xmp.dc_title, xmp.dc_description, xmp.dc_creator))
        if xmp and any(str(author).strip() for author in xmp.dc_creator or []):
            identity_keys.append("dc:creator")
    except READ_ERRORS:
        flag("metadata_unreadable", "核查无法解析的 XMP 署名信息")
    if identity_keys:
        flag("author_metadata", "核查署名字段 " + ", ".join(identity_keys))
    if any(word in _compact(value) for word in identities for value in metadata):
        flag("identity_metadata", "元数据命中指定身份信息")


def _scan(pdf, log, main, identities, flag):
    data = pdf.read_bytes()
    reader = _reader(data)
    info = {"sha256": _sha(data), "page_count": len(reader.pages)}
    _metadata(reader, identities, flag)
    sizes = []
    texts = []
    for number, page in enumerate(reader.pages, 1):
        try:
            sizes.append(tuple(round(float(x), 2) for x in (*page.mediabox, *page.cropbox, page.rotation)))
            texts.append(_read_page(page, lambda code, message: flag(code, message, page=number)))
        except READ_ERRORS:
            if len(sizes) < number:
                sizes.append(None)
            texts.append("")
            flag("page_unreadable", "本页无法解析，须打开原件核查", page=number)
    default_log = pdf.with_suffix(".log")
    if log is not None or main is not None or default_log.is_file():
        log = log or default_log
        info["log"] = status = latex.inspect_log(log)
        if not status["log_present"]:
            flag("log_missing", "未找到编译日志")
        else:
            info["log_sha256"] = latex.sha256_file(log)
            if status["fatal_errors"] or status["unresolved_references"] or status["unresolved_citations"]:
                flag("compile_errors", "编译错误或引用未解析", blocking=True)
            if status["overfull_boxes"]:
                flag("overfull", "按日志中的行号和溢出量核对版面")
    if main:
        try:
            info["body_sha256"] = _source_digest(main, pdf, info)
        except READ_ERRORS as exc:
            flag("compile_proof", str(exc), blocking=True)
    return info, texts, sizes


def _front(texts, index, flag):
    page = index + 1
    text = texts[index] if index < len(texts) else ""
    title, marker, rest = text.partition("摘要")
    terms = re.split(r"关键[词字]", rest, maxsplit=1)
    if not marker or not title or not terms[0].strip("：:"):
        flag("abstract_title", "核对本页的题名和摘要", page=page)
    if len(terms) != 2 or not re.search(r"[^\W\d_]", terms[1]):
        flag("keywords", "核对摘要与关键词是否同页", page=page)
    if any(term in text for term in ("承诺书", "编号专用页", "问题重述")):
        flag("abstract_layout", "摘要页混入前置材料或正文", page=page)


def _disclosure(pages):
    text = "".join(pages)
    if text.count("AI工具使用声明") != 1:
        return None
    declaration, references, _ = text.partition("AI工具使用声明")[2].partition("参考文献")
    if not references or not re.fullmatch(r"\d*本参赛队在竞赛过程中.+?。\d*", declaration):
        return None
    return cumcm_ai_use(declaration)


def _support(path, used, rules, flag, terms, paper_hashes):
    name = rules["ai_detail_file_when_used"]
    if path is None:
        if used:
            flag("support_missing", f"请核验支撑包内的 {name}")
        return {}
    limit = int(rules["max_support_mb"]) * 1024 * 1024
    if path.stat().st_size > limit:
        raise ValueError("支撑包超出当届大小限制")
    data = path.read_bytes()
    evidence = {"sha256": _sha(data)}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if any(term in _compact(name) for name in archive.namelist() for term in terms):
            flag("identity_path", "支撑包文件名命中指定身份信息")
        entries = [entry for entry in archive.infolist() if not entry.is_dir()
                   and PurePosixPath(entry.filename.replace("\\", "/")).name == name]
        if used is False and entries:
            flag("unexpected_ai_detail", "未使用 AI 的声明与支撑包不一致")
        if used:
            if len(entries) != 1:
                flag("ai_detail_count", f"支撑包须含一份 {name}", blocking=True)
                return evidence
            entry = entries[0]
            member = PurePosixPath(entry.filename.replace("\\", "/"))
            if member.is_absolute() or ".." in member.parts:
                raise ValueError("AI 详情文件路径异常")
            if entry.file_size > limit:
                flag("ai_detail_size", "AI 详情解压后较大，请单独核验")
                return evidence
            detail = archive.read(entry)
            digest = _sha(detail)
            if digest in paper_hashes:
                flag("ai_detail_is_paper", "AI 详情与论文文件相同", blocking=True)
            reader = _reader(detail)
            _metadata(reader, terms, flag)
            pages = reader.pages
            has_content = False
            for number, page in enumerate(pages, 1):
                text = _compact(page.extract_text())
                if any(term in text for term in terms):
                    flag("identity_text", "AI 详情命中指定身份信息", page=number)
                if (text and not text.isdigit()) or _painted(page):
                    has_content = True
            if not has_content:
                flag("ai_detail_empty", "AI 详情文件疑似空白")
            evidence["ai_detail_pages"] = len(pages)
            evidence["ai_detail_sha256"] = digest
    return evidence


def audit_pdf_presentation(pdf: Path, *, log=None, main=None, print_pdf=None, print_log=None,
                           print_main=None, cumcm_edition=None, ai_use=None, support_zip=None,
                           identity=(), profiles=PROFILES):
    findings = []
    report = {"findings": findings}

    def flag(code, message, *, variant="electronic", page=None, blocking=False):
        findings.append({"code": code, "variant": variant, "page": page, "message": message,
                         "severity": "blocking" if blocking else "review_required"})

    terms = {_compact(s) for s in identity if _compact(s)}
    rules = None
    if cumcm_edition is not None:
        try:
            candidate = yaml.safe_load(profiles.read_bytes())["profiles"]["cumcm"]["edition_rules"]
            if (str(cumcm_edition) == str(candidate["edition"]) == "2026"
                    and candidate["verification_status"] == "verified"
                    and all(candidate.get(key) for key in ("verified_at", "source", "ai_rule_source"))):
                rules = candidate["paper"]
        except READ_ERRORS:
            pass
        if rules is None:
            flag("edition_unverified", "当届规则未核实")
    elif ai_use or support_zip:
        flag("edition_required", "核验 AI 声明与支撑包需要明确竞赛届次")

    geometry = {}
    declarations = {}

    def scan(variant, file, log_path, source):
        def add(code, message, **kwargs):
            flag(code, message, variant=variant, **kwargs)
        try:
            info, texts, sizes = _scan(file, log_path, source, terms, add)
        except READ_ERRORS as exc:
            add("pdf_unreadable", str(exc), blocking=True)
            return []
        report[variant] = info
        offset = 0
        if variant == "print":
            if len(texts) >= 2 and "承诺书" in texts[0] and "编号专用页" in texts[1]:
                offset = 2
            elif rules:
                add("print_preface", "核对打印版前两页的承诺书和编号专用页")
        if rules or any("摘要" in text for text in texts):
            _front(texts, offset, add)
        geometry[variant] = sizes[offset:]
        for page, text in enumerate(texts[offset:], offset + 1):
            if rules and ("编号专用页" in text or text.startswith("承诺书")):
                add("unexpected_preface", "核对混入正文的前置页", page=page)
            if any(term in text for term in terms):
                add("identity_text", "正文命中指定身份信息", page=page)
        if rules:
            actual = declarations[variant] = _disclosure(texts[offset:])
            if actual is None:
                add("ai_declaration", "核对参考文献前的 AI 声明及实际用途")
            elif ai_use and actual != ai_use:
                add("ai_conflict", "AI 声明与实际使用情况不符", blocking=True)
        return texts[offset:]

    pages = scan("electronic", pdf, log, main)
    if print_pdf is not None:
        printed = scan("print", print_pdf, print_log, print_main)
        if pages and printed:
            mismatches = [i+1 for i, (a, b) in enumerate(zip(pages, printed)) if a != b]
            if mismatches or len(pages) != len(printed):
                flag("common_pages", "核对两版共同页的文字和页数", variant="pair")
            changed = [i for i, (a, b) in enumerate(zip(geometry["electronic"], geometry["print"]), 1) if a != b]
            for number in changed:
                flag("page_geometry", "核对共同页的纸张、裁切框与方向", variant="pair", page=number)
            sources = [report[k].get("body_sha256") for k in ("electronic", "print")]
            if not all(sources):
                flag("source_unverified", "核对两版各自的主文件及编译报告", variant="pair")
            elif sources[0] != sources[1]:
                flag("source_mismatch", "两版的正文来源不同", variant="pair", blocking=True)
            report["comparison"] = {"different_text_pages": mismatches, "different_layout_pages": changed,
                                    "same_page_count": len(pages) == len(printed),
                                    "same_source": sources[0] == sources[1] if all(sources) else None}
        else:
            flag("no_shared_pages", "两版没有可核对的共同页", variant="pair")
    elif print_main or print_log:
        flag("print_missing", "未提供打印版 PDF", variant="print")

    if rules and pages:
        report["ai_declaration"] = declarations["electronic"]
        if ai_use is None:
            flag("ai_facts", "按实际使用情况核对 AI 声明")
        evidence = {ai_use, *declarations.values()} - {None}
        used = "used" in evidence if evidence else None

        def detail_flag(code, message, **kwargs):
            flag(code, message, variant="support", **kwargs)

        try:
            hashes = {report[k]["sha256"] for k in declarations}
            report["support"] = _support(support_zip, used, rules, detail_flag, terms, hashes)
        except READ_ERRORS as exc:
            flag("support_invalid", str(exc), variant="support", blocking=True)
    report["status"] = ("blocking" if any(f["severity"] == "blocking" for f in findings)
                        else "review_required" if findings else "no_findings")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    for option in ("log", "main", "print-pdf", "print-log", "print-main", "support-zip"):
        parser.add_argument("--" + option, type=Path)
    parser.add_argument("--cumcm-edition")
    parser.add_argument("--ai-use", choices=["used", "unused"])
    parser.add_argument("--identity", action="append", default=[], metavar="TERM")
    result = audit_pdf_presentation(**vars(parser.parse_args()))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return {"no_findings": 0, "review_required": 1, "blocking": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
