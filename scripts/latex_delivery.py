#!/usr/bin/env python3
"""Deterministic LaTeX source, audit, and compile-attestation utilities.

The source bundle contains the active project-root-relative TeX include graph plus
project-local bibliography, recursively referenced class/style/support files, and
graphics referenced by that graph. Compile reports bind the PDF to that source bundle,
the formal LaTeX audit attestation, the selected compile-profile definition, and the
actual compilation log.
"""
from __future__ import annotations

import paper_policy as PAPER
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml
import project_transaction as PROJECT_TX

from prepare_cumcm_class import is_audited_cumcm_class

INCLUDE_RE = re.compile(r"\\(?:input|include)\s*\{([^{}]+)\}")
CONDITIONAL_INPUT_RE = re.compile(r"\\(?:InputIfFileExists|IfFileExists)\s*\{([^{}]*)\}")
INCLUDEONLY_RE = re.compile(r"\\includeonly\s*\{([^{}]*)\}")
DOCUMENTCLASS_RE = re.compile(r"\\documentclass(?:\[[^\]]*\])?\{([^{}]+)\}")
LOADCLASS_RE = re.compile(r"\\LoadClass(?:\[[^\]]*\])?\{([^{}]+)\}")
USEPACKAGE_RE = re.compile(r"\\usepackage(?:\[[^\]]*\])?\{([^{}]+)\}")
REQUIREPACKAGE_RE = re.compile(r"\\RequirePackage(?:\[[^\]]*\])?\{([^{}]+)\}")
ADDBIB_RE = re.compile(r"\\addbibresource(?:\[[^\]]*\])?\{([^{}]+)\}")
BIBLIOGRAPHY_RE = re.compile(r"\\bibliography\{([^{}]+)\}")
GRAPHICS_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^{}]+)\}")
V5_GRAPHICS_COMMAND_RE = re.compile(r"\\includegraphics\b")
V5_GRAPHICS_RE = re.compile(r"\\includegraphics(?:\s*\[[^\]]*\])?\s*\{([^{}]+)\}")
V5_LITERAL_IMAGE_RE = re.compile(r"[\w./-]+\Z")
GRAPHICSPATH_RE = re.compile(r"\\graphicspath\s*\{((?:\{[^{}]*\}\s*)+)\}")
GRAPHIC_DIR_RE = re.compile(r"\{([^{}]*)\}")
VERBATIM_ENV_RE = re.compile(
    r"\\begin\{(?:verbatim|Verbatim|lstlisting|minted)\}.*?\\end\{(?:verbatim|Verbatim|lstlisting|minted)\}",
    re.S,
)
TEXT_SUFFIXES = {".tex", ".bib", ".cls", ".sty", ".cfg", ".def"}
SUPPORT_INPUT_SUFFIXES = (".tex", ".cfg", ".def", ".sty", ".cls")
GRAPHIC_SUFFIXES = (".pdf", ".png", ".jpg", ".jpeg", ".eps", ".svg", ".tif", ".tiff")
SKILL_ROOT = Path(__file__).resolve().parent.parent
COMPILE_PROFILES_PATH = SKILL_ROOT / "core" / "compile_profiles.yaml"
GENERATED_INPUT_SUFFIXES = {".aux", ".bbl", ".toc", ".out", ".lof", ".lot", ".bcf", ".nav", ".snm", ".vrb"}


def _split_code_comment(line: str) -> str:
    backslashes = 0
    for index, char in enumerate(line):
        if char == "\\":
            backslashes += 1
            continue
        if char == "%" and backslashes % 2 == 0:
            return line[:index]
        backslashes = 0
    return line


def executable_tex(text: str) -> str:
    text = VERBATIM_ENV_RE.sub("\n", text)
    return "".join(_split_code_comment(line) for line in text.splitlines(keepends=True))


def _safe_project_path(root: Path, token: str, suffix: str | None = None) -> Path | None:
    raw = Path(token.strip())
    if suffix and raw.suffix == "":
        raw = raw.with_suffix(suffix)
    if raw.is_absolute():
        return None
    candidate = (root / raw).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def _discover_tex_graph(main: Path) -> tuple[set[Path], str]:
    root = main.parent.resolve()
    visited: set[Path] = set()
    stack: list[Path] = []
    texts: list[str] = []

    def walk(path: Path) -> None:
        resolved = path.resolve()
        if resolved in stack:
            cycle = " -> ".join(item.relative_to(root).as_posix() for item in [*stack, resolved])
            raise ValueError(f"LaTeX include cycle: {cycle}")
        if resolved in visited:
            return
        if not resolved.is_file():
            raise ValueError(f"LaTeX source missing: {resolved}")
        visited.add(resolved)
        stack.append(resolved)
        text = resolved.read_text(encoding="utf-8-sig", errors="strict")
        code = executable_tex(text)
        texts.append(code)
        for target in INCLUDE_RE.findall(code):
            child = _safe_project_path(root, target, ".tex")
            if child is None or not child.is_file():
                relative = resolved.relative_to(root).as_posix()
                raise ValueError(f"LaTeX include missing or outside project: {relative} -> {target}")
            walk(child)
        stack.pop()

    walk(main)
    return visited, "\n".join(texts)


def _declared_support_files(root: Path, text: str) -> list[Path]:
    candidates: list[Path] = []
    for pattern, suffix in (
        (DOCUMENTCLASS_RE, ".cls"),
        (LOADCLASS_RE, ".cls"),
        (USEPACKAGE_RE, ".sty"),
        (REQUIREPACKAGE_RE, ".sty"),
    ):
        for raw_names in pattern.findall(text):
            for name in raw_names.split(","):
                candidate = _safe_project_path(root, name.strip(), suffix)
                if candidate is not None and candidate.is_file():
                    candidates.append(candidate)
    return candidates


def _resolve_support_input(root: Path, token: str) -> Path | None:
    if not token.strip() or re.search(r"[\\#$]", token) or _safe_project_path(root, token) is None:
        raise ValueError(f"Cannot bind nonliteral or outside-project LaTeX input: {token}")
    raw = Path(token.strip())
    if raw.suffix:
        candidate = _safe_project_path(root, token)
        return candidate if candidate is not None and candidate.is_file() else None
    for suffix in SUPPORT_INPUT_SUFFIXES:
        candidate = _safe_project_path(root, token, suffix)
        if candidate is not None and candidate.is_file():
            return candidate
    return None


def _discover_local_support_files(root: Path, seed_text: str, *, v5_graphics: bool = False) -> tuple[set[Path], str]:
    discovered: set[Path] = set()
    queue = list(_declared_support_files(root, seed_text))
    for token in CONDITIONAL_INPUT_RE.findall(seed_text):
        candidate = _resolve_support_input(root, token)
        if candidate is not None:
            queue.append(candidate)
    texts: list[str] = []
    while queue:
        path = queue.pop(0).resolve()
        if path in discovered:
            continue
        discovered.add(path)
        raw = path.read_bytes()
        code = executable_tex(raw.decode("utf-8-sig"))
        # V5 checks each literal image at its stated path and verifies the recorder.
        if v5_graphics and is_audited_cumcm_class(path, raw):
            code = GRAPHICSPATH_RE.sub("", code)
        texts.append(code)
        for candidate in _declared_support_files(root, code):
            if candidate.resolve() not in discovered:
                queue.append(candidate)
        for target in INCLUDE_RE.findall(code) + CONDITIONAL_INPUT_RE.findall(code):
            candidate = _resolve_support_input(root, target)
            if candidate is not None and candidate.resolve() not in discovered:
                queue.append(candidate)
    return discovered, "\n".join(texts)


def formal_assembly_issues(main: Path) -> list[str]:
    """A development includeonly selection cannot certify an omitted chapter."""
    root = main.resolve().parent
    texts = [executable_tex(path.read_text(encoding="utf-8-sig"))
             for path in source_bundle_files(main) if path.suffix.lower() in TEXT_SUFFIXES - {".bib"}]
    code = "\n".join(texts)
    selections = INCLUDEONLY_RE.findall(code)
    if not selections:
        return []
    includes = re.findall(r"\\include\s*\{([^{}]+)\}", code)
    if len(selections) != 1:
        return ["正式全量编译不能证明多处 includeonly 的生效范围；请移除局部选择后重编译"]
    targets = selections[0].split(",") if selections[0].strip() else []
    if any(re.search(r"[\\#$]", token) for token in targets + includes):
        return ["正式全量编译不能证明动态 includeonly 范围；请使用完整静态装配"]
    selected = {_safe_project_path(root, token, ".tex") for token in targets}
    omitted = [token for token in includes if _safe_project_path(root, token, ".tex") not in selected]
    return [f"includeonly 排除了正式章节 {', '.join(omitted)}；局部预览不能取得全量编译证明"] if omitted else []


def _graphic_dirs(root: Path, combined: str) -> list[Path]:
    directories = [root]
    for block in GRAPHICSPATH_RE.findall(combined):
        for token in GRAPHIC_DIR_RE.findall(block):
            candidate = _safe_project_path(root, token)
            if candidate is not None and candidate.is_dir() and candidate not in directories:
                directories.append(candidate)
    return directories


def _resolve_graphic(root: Path, token: str, directories: Iterable[Path]) -> Path | None:
    raw = Path(token.strip())
    search: list[Path] = []
    for directory in directories:
        if raw.suffix:
            search.append((directory / raw).resolve())
        else:
            search.extend((directory / raw).with_suffix(suffix).resolve() for suffix in GRAPHIC_SUFFIXES)
    for candidate in search:
        try:
            candidate.relative_to(root)
        except ValueError:
            continue
        if candidate.is_file():
            return candidate
    return None


def _v5_lexical(path: Path) -> Path:
    """Normalize spelling without following a symlink or Windows junction."""
    lexical = Path(os.path.abspath(path))
    if os.name == "nt":
        from stage_code import _expand_windows_short_path

        lexical = _expand_windows_short_path(lexical)
    return lexical


def _v5_has_link_component(path: Path) -> bool:
    path = Path.cwd() / path
    for component in (path, *path.parents):
        try:
            metadata = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(metadata.st_mode) or (
            getattr(metadata, "st_reparse_tag", 0)
            == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1)
        ):
            return True
    return False


def _v5_no_alias(path: Path, label: str) -> Path:
    lexical = _v5_lexical(path)
    actual = lexical.resolve(strict=True)
    if _v5_has_link_component(path) or lexical != actual:
        raise ValueError(f"v5 {label} uses a symbolic-link/junction alias: {path}")
    return actual


def _v5_graphic_context(
    main: Path,
    project_root: Path,
    allowed_external_graphics: Mapping[str, Path] | None,
) -> tuple[Path, Path, dict[str, Path]]:
    project = _v5_no_alias(project_root, "project root")
    main_path = _v5_no_alias(main, "main source")
    root = project / "final_latex"
    expected_main = _selected_latex_main(project)
    if main_path != expected_main or not root.is_dir():
        raise ValueError(
            "v5 proof requires the current policy's selected LaTeX entrypoint under final_latex"
        )
    approved: dict[str, Path] = {}
    for token, value in (allowed_external_graphics or {}).items():
        if not isinstance(token, str) or not token.startswith("../figures/") or (
            not V5_LITERAL_IMAGE_RE.fullmatch(token) or
            any(part in ("", ".", "..") for part in token.split("/")[2:])
        ):
            raise ValueError(f"v5 approved external graphic token is not literal ../figures path: {token}")
        image_path = Path(value)
        if not image_path.is_absolute():
            raise ValueError(f"v5 approved graphic path must be absolute: {value}")
        image = _v5_no_alias(image_path, "approved graphic")
        expected = _v5_lexical(root / token)
        if image != expected or not image.is_relative_to(project / "figures") or (
            image.suffix.lower() not in GRAPHIC_SUFFIXES or not image.is_file()
        ):
            raise ValueError(f"v5 approved graphic does not match literal project image: {token}")
        approved[token] = image
    return project, root, approved


def _v5_check_local_source_aliases(root: Path, files: set[Path], bib_path: Path | None) -> None:
    """Reject aliases hidden by the legacy resolver's canonical path set."""
    if bib_path is not None and bib_path.is_file():
        _v5_no_alias(bib_path, "bibliography")
    if (root / "references.bib").is_file():
        _v5_no_alias(root / "references.bib", "bibliography")
    for path in files:
        code = executable_tex(path.read_text(encoding="utf-8-sig", errors="strict"))
        for token in INCLUDE_RE.findall(code) + CONDITIONAL_INPUT_RE.findall(code):
            selected = _resolve_support_input(root, token)
            if selected is not None:
                raw = root / token.strip()
                if not raw.suffix:
                    raw = raw.with_suffix(selected.suffix)
                _v5_no_alias(raw, "TeX/support include")
        for pattern, suffix in (
            (DOCUMENTCLASS_RE, ".cls"), (LOADCLASS_RE, ".cls"),
            (USEPACKAGE_RE, ".sty"), (REQUIREPACKAGE_RE, ".sty"),
        ):
            for names in pattern.findall(code):
                for name in names.split(","):
                    raw = root / name.strip()
                    if not raw.suffix:
                        raw = raw.with_suffix(suffix)
                    if raw.is_file():
                        _v5_no_alias(raw, "class/package")
        for token in ADDBIB_RE.findall(code) + [
            item.strip() for names in BIBLIOGRAPHY_RE.findall(code) for item in names.split(",")
        ]:
            raw = root / token.strip()
            if not raw.suffix:
                raw = raw.with_suffix(".bib")
            if raw.is_file():
                _v5_no_alias(raw, "bibliography")


def _v5_source_bundle_files(
    main: Path, bib_path: Path | None, project_root: Path,
    allowed_external_graphics: Mapping[str, Path] | None,
) -> list[Path]:
    project, root, approved = _v5_graphic_context(main, project_root, allowed_external_graphics)
    files = set(source_bundle_files(main, bib_path))  # Preserve the v4 local-source discovery.
    visited, combined = _discover_tex_graph(main)
    support_files, support_text = _discover_local_support_files(root, combined, v5_graphics=True)
    _v5_check_local_source_aliases(root, visited | support_files, bib_path)
    code = "\n".join((combined, support_text))
    if re.search(r"\\graphicspath\b", code):
        raise ValueError("v5 proof cannot resolve an active graphicspath")
    used_external: set[str] = set()
    for command in V5_GRAPHICS_COMMAND_RE.finditer(code):
        match = V5_GRAPHICS_RE.match(code, command.start())
        if match is None:
            raise ValueError("v5 proof cannot resolve dynamic or malformed includegraphics")
        token = match.group(1)
        if not V5_LITERAL_IMAGE_RE.fullmatch(token) or token.startswith("/") or "//" in token:
            raise ValueError(f"v5 proof requires literal includegraphics path: {token}")
        if token.startswith("../"):
            if token not in approved:
                raise ValueError(f"v5 external includegraphics is not approved by live Figure gate: {token}")
            files.add(approved[token])
            used_external.add(token)
        else:
            if ".." in Path(token).parts:
                raise ValueError(f"v5 graphic path leaves final_latex: {token}")
            if not Path(token).suffix:
                raise ValueError(f"v5 local graphic requires an explicit file extension: {token}")
            graphic = _resolve_graphic(root, token, [root])
            if graphic is None:
                raise ValueError(f"v5 literal includegraphics is missing or ambiguous: {token}")
            lexical_graphic = root / token
            if _v5_no_alias(lexical_graphic, "local graphic") != graphic:
                raise ValueError(f"v5 local graphic is ambiguous: {token}")
            files.add(graphic)
    if used_external != set(approved):
        missing = sorted(set(approved) - used_external)
        raise ValueError(f"v5 approved Figure images were not literally included: {', '.join(missing)}")
    for path in files:
        if not path.is_relative_to(root):
            if path not in approved.values():
                raise ValueError(f"v5 source outside final_latex is not approved: {path}")
        elif not path.is_file():
            raise ValueError(f"v5 source file is missing: {path}")
    return sorted(files, key=lambda path: path.relative_to(project).as_posix())


def source_bundle_files(
    main: Path, bib_path: Path | None = None, *, project_root: Path | None = None,
    allowed_external_graphics: Mapping[str, Path] | None = None,
) -> list[Path]:
    if project_root is not None:
        return _v5_source_bundle_files(main, bib_path, project_root, allowed_external_graphics)
    if allowed_external_graphics is not None:
        raise ValueError("v5 graphic allowlist requires project_root")
    main = main.resolve()
    root = main.parent.resolve()
    visited, combined = _discover_tex_graph(main)
    files = set(visited)
    support_files, support_text = _discover_local_support_files(root, combined)
    files.update(support_files)
    all_text = "\n".join(item for item in (combined, support_text) if item)

    bib_candidates: list[Path] = []
    if bib_path is not None:
        bib_candidates.append(bib_path.resolve())
    for token in ADDBIB_RE.findall(all_text):
        candidate = _safe_project_path(root, token, ".bib")
        if candidate is not None:
            bib_candidates.append(candidate)
    for block in BIBLIOGRAPHY_RE.findall(all_text):
        for token in block.split(","):
            candidate = _safe_project_path(root, token.strip(), ".bib")
            if candidate is not None:
                bib_candidates.append(candidate)
    default_bib = root / "references.bib"
    if default_bib.is_file():
        bib_candidates.append(default_bib)
    for candidate in bib_candidates:
        try:
            candidate.relative_to(root)
        except ValueError:
            continue
        if candidate.is_file():
            files.add(candidate)

    directories = _graphic_dirs(root, all_text)
    for token in GRAPHICS_RE.findall(all_text):
        graphic = _resolve_graphic(root, token, directories)
        if graphic is not None:
            files.add(graphic)

    return sorted(files, key=lambda path: path.relative_to(root).as_posix())


def sha256_file(path: Path) -> str:
    path = path.resolve()
    if path.suffix.lower() in TEXT_SUFFIXES:
        text = path.read_text(encoding="utf-8-sig", errors="strict").replace("\r\n", "\n").replace("\r", "\n")
        payload = text.encode("utf-8")
    else:
        payload = path.read_bytes()
    return hashlib.sha256(payload).hexdigest()


def _proof_path_identity_issue(
    *, field: str, raw: Any, expected: Path, latex_root: Path,
) -> str | None:
    """Require writer-canonical relative identities for proof carrier fields."""
    root = latex_root.resolve()
    target = expected.resolve()
    try:
        expected_relative = target.relative_to(root).as_posix()
    except ValueError:
        return f"{field}目标越出当前LaTeX工程"
    if not isinstance(raw, str) or raw != expected_relative:
        return f"{field}与当前选定载体不一致或不是规范的LaTeX工程相对路径"
    return None


def source_bundle_snapshot(
    main: Path, bib_path: Path | None = None, *, project_root: Path | None = None,
    allowed_external_graphics: Mapping[str, Path] | None = None,
) -> dict[str, Any]:
    input_main = Path(main)
    main = input_main.resolve()
    root = project_root.resolve() if project_root is not None else main.parent.resolve()
    files = source_bundle_files(input_main if project_root is not None else main,
                                bib_path=bib_path, project_root=project_root,
                                allowed_external_graphics=allowed_external_graphics)
    digest = hashlib.sha256()
    records: list[dict[str, str]] = []
    for path in files:
        relative = path.relative_to(root).as_posix()
        file_hash = sha256_file(path)
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(file_hash))
        records.append({"path": relative, "sha256": file_hash})
    return {
        "source_bundle_sha256": digest.hexdigest(),
        "source_files": records,
        "source_file_count": len(records),
    }


@lru_cache(maxsize=1)
def _tex_environment_roots() -> tuple[Path, ...]:
    """System TeX packages belong to the installed environment, not project source."""
    executable = shutil.which("kpsewhich")
    if executable is None:
        return ()
    roots = [path.resolve() for path in (
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
        Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
        Path.home() / ".local/share/fonts", Path.home() / ".fonts",
    ) if path.is_dir()]
    for variable in ("TEXMFROOT", "TEXMFDIST", "TEXMFLOCAL", "TEXMFVAR", "TEXMFSYSVAR",
                     "TEXMFCONFIG", "TEXMFSYSCONFIG", "TEXMFHOME"):
        result = subprocess.run([executable, f"-var-value={variable}"], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=10, check=False)
        value = result.stdout.strip()
        if result.returncode == 0 and value and Path(value).is_absolute() and Path(value).is_dir():
            roots.append(Path(value).resolve())
    return tuple(roots)


def _v5_recorded_input_snapshot(
    main: Path, project_root: Path,
    allowed_external_graphics: Mapping[str, Path] | None,
) -> dict[str, Any]:
    project, root, approved = _v5_graphic_context(main, project_root, allowed_external_graphics)
    main = main.resolve()
    recorder = main.with_suffix(".fls")
    if not recorder.is_file():
        return {"recorder": recorder.relative_to(root).as_posix(), "recorder_sha256": None, "actual_input_files": [],
                "dependency_issues": ["缺少实际编译 recorder (.fls)；请使用当前 render_paper.py 重编译"]}
    issues: list[str] = []
    lines = recorder.read_text(encoding="utf-8-sig", errors="strict").splitlines()
    outputs = {(root / line[7:].strip().strip('"')).resolve()
               for line in lines if line.startswith("OUTPUT ")}
    inputs: set[Path] = set()
    cwd = root
    for line in lines:
        if line.startswith("PWD "):
            try:
                cwd = _v5_no_alias(Path(line[4:].strip()), "recorder PWD")
            except (OSError, ValueError) as exc:
                issues.append(f"recorder 工作目录存在别名或不可核对: {exc}")
                continue
            if cwd != root:
                issues.append("recorder 的工作目录不属于当前 LaTeX 工程；请重编译")
        elif line.startswith("INPUT "):
            raw = Path(line[6:].strip().strip('"'))
            supplied = raw if raw.is_absolute() else cwd / raw
            lexical = _v5_lexical(supplied)
            path = lexical.resolve()
            if path.is_relative_to(project):
                if _v5_has_link_component(supplied) or lexical != path:
                    issues.append(f"实际项目输入使用符号链接或 junction 别名: {supplied}")
                if (path in outputs and (
                    path.suffix.lower() in GENERATED_INPUT_SUFFIXES
                    or path == main.with_suffix(".run.xml")
                )) or path == main.with_suffix(".bbl"):
                    continue
                inputs.add(path)
                if not path.is_relative_to(root) and path not in approved.values():
                    issues.append(f"实际项目输入不属于 final_latex 或获准 Figure 图片: {path.relative_to(project).as_posix()}")
            elif not any(path.is_relative_to(system) for system in _tex_environment_roots()):
                issues.append(f"实际输入越出工程且不属于 TeX/字体安装环境: {path}")
    if main not in inputs:
        issues.append("recorder 未记录当前主文件；不能证明实际编译来源")
    declared_tex, _ = _discover_tex_graph(main)
    for omitted in sorted(declared_tex - inputs):
        issues.append(f"静态装配的正文未被实际编译读取: {omitted.relative_to(project).as_posix()}；不能取得全量证明")
    for token, image in sorted(approved.items()):
        if image not in inputs:
            issues.append(f"获准 Figure 图片未被实际编译读取: {token}")
    declared = set(source_bundle_files(main, project_root=project,
                                       allowed_external_graphics=approved))
    records: list[dict[str, str]] = []
    for path in sorted(inputs):
        relative = path.relative_to(project).as_posix()
        if not path.is_file():
            issues.append(f"实际编译输入已缺失: {relative}")
        else:
            records.append({"path": relative, "sha256": sha256_file(path)})
        if path not in declared:
            issues.append(f"实际编译输入未被静态审计覆盖: {relative}；请使用可绑定的显式项目输入")
    return {"recorder": recorder.relative_to(root).as_posix(), "recorder_sha256": sha256_file(recorder),
            "actual_input_files": records, "dependency_issues": issues}


def recorded_input_snapshot(
    main: Path, *, project_root: Path | None = None,
    allowed_external_graphics: Mapping[str, Path] | None = None,
) -> dict[str, Any]:
    """Reconcile recorder-observed project inputs with the pre-audited source set.

    Unknown project inputs fail closed; generated auxiliaries and installed TeX assets
    are not promoted to independent source facts. No synthetic recorder is generated.
    """
    if project_root is not None:
        return _v5_recorded_input_snapshot(main, project_root, allowed_external_graphics)
    if allowed_external_graphics is not None:
        raise ValueError("v5 graphic allowlist requires project_root")
    root = main.resolve().parent
    recorder = main.with_suffix(".fls")
    issues: list[str] = []
    inputs: set[Path] = set()
    if not recorder.is_file():
        return {"recorder": recorder.name, "recorder_sha256": None, "actual_input_files": [],
                "dependency_issues": ["缺少实际编译 recorder (.fls)；请使用当前 render_paper.py 重编译"]}
    lines = recorder.read_text(encoding="utf-8-sig", errors="strict").splitlines()
    outputs = {(root / line[7:].strip().strip('"')).resolve()
               for line in lines if line.startswith("OUTPUT ")}
    cwd = root
    for line in lines:
        if line.startswith("PWD "):
            cwd = Path(line[4:].strip()).resolve()
            if cwd != root:
                issues.append("recorder 的工作目录不属于当前 LaTeX 工程；请重编译")
        elif line.startswith("INPUT "):
            raw = Path(line[6:].strip().strip('"'))
            path = (raw if raw.is_absolute() else cwd / raw).resolve()
            if path.is_relative_to(root):
                if (path in outputs and (
                    path.suffix.lower() in GENERATED_INPUT_SUFFIXES
                    or path == main.with_suffix(".run.xml").resolve()
                )) or path == main.with_suffix(".bbl").resolve():
                    continue
                inputs.add(path)
            else:
                if not any(path.is_relative_to(system) for system in _tex_environment_roots()):
                    issues.append(f"实际输入越出工程且不属于 TeX/字体安装环境: {path}")
    if main.resolve() not in inputs:
        issues.append("recorder 未记录当前主文件；不能证明实际编译来源")
    declared_tex, _ = _discover_tex_graph(main)
    for omitted in sorted(declared_tex - inputs):
        issues.append(f"静态装配的正文未被实际编译读取: {omitted.relative_to(root).as_posix()}；不能取得全量证明")
    declared = set(source_bundle_files(main))
    records = []
    for path in sorted(inputs):
        relative = path.relative_to(root).as_posix()
        if not path.is_file():
            issues.append(f"实际编译输入已缺失: {relative}")
        else:
            records.append({"path": relative, "sha256": sha256_file(path)})
        if path not in declared:
            issues.append(f"实际编译输入未被静态审计覆盖: {relative}；请使用可绑定的显式项目输入")
    return {"recorder": recorder.name, "recorder_sha256": sha256_file(recorder),
            "actual_input_files": records, "dependency_issues": issues}


def profile_fingerprint(profile_config: Mapping[str, Any]) -> str:
    """Hash the machine-readable profile definition without depending on YAML layout."""
    payload = json.dumps(profile_config, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def current_profile_config(profile_name: str) -> Mapping[str, Any] | None:
    if not COMPILE_PROFILES_PATH.is_file():
        return None
    payload = yaml.safe_load(COMPILE_PROFILES_PATH.read_text(encoding="utf-8")) or {}
    profile = (payload.get("profiles") or {}).get(profile_name)
    return profile if isinstance(profile, Mapping) else None


def uses_profile_override(
    profile_config: Mapping[str, Any] | None,
    *,
    engine: str,
    bibliography: str,
    sequence: Iterable[str],
) -> bool:
    if not profile_config:
        return False
    canonical_engine = str(profile_config.get("engine", ""))
    canonical_bib = str(profile_config.get("bibliography", ""))
    canonical_sequence = [str(item) for item in profile_config.get("sequence", [])]
    return (
        engine != canonical_engine
        or bibliography != canonical_bib
        or list(sequence) != canonical_sequence
    )


def inspect_log(log_path: Path) -> dict[str, Any]:
    if not log_path.is_file():
        return {
            "log_present": False,
            "fatal_errors": 1,
            "unresolved_references": 0,
            "unresolved_citations": 0,
            "overfull_boxes": 0,
        }
    text = log_path.read_text(encoding="utf-8", errors="ignore")
    ref_count = len(re.findall(r"LaTeX Warning: Reference .*? undefined", text))
    cite_count = len(re.findall(r"LaTeX Warning: Citation .*? undefined", text))
    if ref_count == 0 and "There were undefined references." in text:
        ref_count = 1
    if cite_count == 0 and "There were undefined citations." in text:
        cite_count = 1
    fatal = len(re.findall(r"(?:LaTeX Error|Undefined control sequence|Fatal error occurred)", text))
    overfull = len(re.findall(r"Overfull \\[hv]box", text))
    return {
        "log_present": True,
        "fatal_errors": fatal,
        "unresolved_references": ref_count,
        "unresolved_citations": cite_count,
        "overfull_boxes": overfull,
    }


def _claim_text_proof_issues(*, project: Path, main: Path,
                             report: Mapping[str, Any]) -> list[str]:
    """Replay the current B2 gate and bind formal audit to its whole read set."""
    from claim_consumption import formal_text_gate

    latex_root = project.resolve()
    project_root = latex_root.parent if latex_root.name == 'final_latex' else latex_root
    gate = formal_text_gate(project_root, tex_main=main)
    recorded = report.get('claim_text_gate')
    if gate['status'] == 'failed':
        return ['当前B2正式文本门未通过: ' + '; '.join(gate['issues'][:8])]
    if gate['status'] == 'not_applicable':
        return ['B2策略在审计后变化；latex_audit_report stale'] if recorded is not None else []
    if not isinstance(recorded, Mapping) or recorded.get('status') != 'passed':
        return ['latex_audit_report缺少当前B2正式文本门证明；请重新审计']
    if (recorded.get('policy_protocol_version') != gate.get('policy_protocol_version')
            or recorded.get('mode') != gate.get('mode')
            or recorded.get('observed_sources') != gate['observed_sources']):
        return ['B2 State/Framework/工作簿/LaTeX读集在审计后变化；latex_audit_report stale']
    return []


def _project_root_for_main(main: Path) -> Path:
    """Locate the project whose selected LaTeX source contains ``main``."""
    resolved = main.resolve()
    for candidate in resolved.parents:
        if ((candidate / "state/project_state.yaml").is_file()
                and resolved.is_relative_to(candidate / "final_latex")):
            return candidate
    return resolved.parent.parent if resolved.parent.name == "final_latex" else resolved.parent


def require_latex_working_directory(project: Path, main: Path) -> None:
    """Bind the compiler's working directory to its actual main source."""
    try:
        directory = _v5_no_alias(Path(project), "LaTeX working directory")
        source = _v5_no_alias(Path(main), "main source")
    except (OSError, ValueError) as exc:
        raise PROJECT_TX.ProjectFormatError(str(exc)) from exc
    if source.parent != directory:
        raise PROJECT_TX.ProjectFormatError("LaTeX主文件与编译目录不一致")


def require_latex_output_path(path: Path, label: str) -> Path:
    """Check an output path before creating or replacing its file."""
    try:
        if _v5_has_link_component(path):
            raise ValueError(f"{label}目标不能使用符号链接或junction")
        lexical = _v5_lexical(path)
        destination = lexical.resolve()
        if lexical != destination:
            raise ValueError(f"{label}目标路径存在别名")
    except (OSError, ValueError) as exc:
        raise PROJECT_TX.ProjectFormatError(str(exc)) from exc
    return destination


def _require_report_destination(root: Path, report_path: Path, label: str) -> None:
    destination = require_latex_output_path(report_path, label)
    for directory in (destination.parent, *destination.parent.parents):
        if directory == root:
            if any(destination == root / relative for relative in (
                *PROJECT_TX.PROJECT_MARKER_PATHS, PROJECT_TX.LOCK_RELATIVE_PATH,
            )):
                raise PROJECT_TX.ProjectFormatError(f"{label}不能覆盖项目治理文件")
            return
        if any(os.path.lexists(directory / relative) for relative in PROJECT_TX.PROJECT_MARKER_PATHS):
            raise PROJECT_TX.ProjectFormatError(f"{label}目标属于另一个项目")


def require_paper_write(
    main: Path, *, template_smoke: bool = False,
    working_directory: Path | None = None, report_path: Path | None = None,
    report_label: str = "审计报告",
) -> None:
    main = Path(main)
    require_latex_working_directory(working_directory if working_directory is not None else main.parent, main)
    root = _project_root_for_main(main)
    if template_smoke:
        PROJECT_TX.require_template_workspace(root)
    else:
        PROJECT_TX.require_current_project(root)
    if report_path is not None:
        _require_report_destination(root, Path(report_path), report_label)
    if not template_smoke:
        PROJECT_TX._check_recovery_identity(root)


def _claim_policy(project: Path) -> Mapping[str, Any] | None:
    state_path = project / "state/project_state.yaml"
    if not state_path.is_file():
        return None
    state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
    if not isinstance(state, Mapping):
        raise ValueError("project State is malformed; cannot select LaTeX proof version")
    if issue := PAPER.current_issue(state, required=True):
        raise ValueError(issue)
    framework = state.get("paper_framework")
    if framework is None:
        return None
    if not isinstance(framework, Mapping):
        raise ValueError("paper_framework is malformed; cannot select LaTeX proof version")
    policy = framework.get("claim_consumption_policy")
    if policy is None:
        return None
    if not isinstance(policy, Mapping):
        raise ValueError("claim_consumption_policy is malformed; cannot select LaTeX proof version")
    return policy


def _selected_latex_main(project: Path) -> Path:
    """Use the 1.5 carrier declaration; preserve the legacy main.tex default."""
    policy = _claim_policy(project)
    pair = ((policy.get("protocol_version"), policy.get("mode"))
            if isinstance(policy, Mapping) else None)
    if pair not in PAPER.SELECTED_FORMATS:
        return (project / "final_latex/main.tex").resolve()
    source = policy.get("paper_source")
    if not isinstance(source, Mapping) or source.get("format") != "latex":
        raise ValueError("B2 1.5 selected carrier is not LaTeX")
    entrypoint = source.get("entrypoint")
    if not isinstance(entrypoint, str) or not entrypoint.strip():
        raise ValueError("B2 1.5 selected LaTeX entrypoint is missing")
    selected = (project / entrypoint).resolve()
    latex_root = (project / "final_latex").resolve()
    if not selected.is_relative_to(latex_root) or selected.suffix.lower() != ".tex":
        raise ValueError("B2 1.5 selected LaTeX entrypoint must stay under final_latex")
    return selected


def _v5_policy_declared(main: Path) -> bool:
    project = _project_root_for_main(main)
    policy = _claim_policy(project)
    if policy is None:
        return False
    pair = (policy.get("protocol_version"), policy.get("mode"))
    legacy = (policy.get("protocol_version") in {"1.3.0", "1.4.0"} or
              policy.get("mode") == "enforce_latex_text_and_figure_chain")
    selected = pair in PAPER.SELECTED_FORMATS
    if selected:
        source = policy.get("paper_source")
        return isinstance(source, Mapping) and source.get("format") == "latex"
    return legacy


def _v5_live_figure_options(main: Path, report: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Reconstruct Figure authority from current project bytes, never a report allowlist."""
    from claim_consumption import formal_figure_gate

    project_root = _project_root_for_main(main)
    policy = _claim_policy(project_root)
    pair = ((policy.get("protocol_version"), policy.get("mode"))
            if isinstance(policy, Mapping) else None)
    selected = pair in PAPER.SELECTED_FORMATS
    if selected:
        from claim_consumption import formal_paper_gate
        gate = formal_paper_gate(project_root)
    else:
        gate = formal_figure_gate(project_root, tex_main=main)
    expected_mode = (pair[1] if selected
                     else "enforce_latex_text_and_figure_chain")
    expected_versions = {pair[0]} if selected else {"1.3.0", "1.4.0"}
    if (gate.get("status") != "passed"
            or gate.get("carrier_format", "latex") != "latex"
            or gate.get("policy_protocol_version") not in expected_versions
            or gate.get("mode") != expected_mode):
        detail = "; ".join(str(x) for x in gate.get("issues", [])[:8])
        raise ValueError("当前 B2 正式 Figure 门未通过" + (": " + detail if detail else ""))
    if report is not None:
        recorded = report.get("claim_figure_gate")
        fields = ("status", "policy_protocol_version", "mode", "carrier_format",
                  "human_semantic_coverage",
                  "observed_sources", "issues", "figure_image_paths", "figure_graphic_bindings")
        expected = {key: gate[key] for key in fields if key in gate}
        if not isinstance(recorded, Mapping) or dict(recorded) != expected:
            raise ValueError("B2 Figure gate 读集或图像绑定在审计后变化；latex_audit_report stale")
    bindings = gate.get("figure_graphic_bindings")
    if not isinstance(bindings, list) or any(
        not isinstance(row, Mapping) or not isinstance(row.get("image_token"), str)
        or not isinstance(row.get("image_path"), str) for row in bindings
    ):
        raise ValueError("当前 B2 Figure gate 缺少确切图像绑定")
    allowlist: dict[str, Path] = {}
    for row in bindings:
        token = row["image_token"]
        image = project_root / row["image_path"]
        if token in allowlist and allowlist[token] != image:
            raise ValueError(f"当前 B2 Figure gate 图像字面路径冲突: {token}")
        allowlist[token] = image
    return {"project_root": project_root, "allowed_external_graphics": allowlist}


def verify_audit_report(
    *,
    project: Path,
    main: Path,
    report: Mapping[str, Any],
    framework_path: Path | None = None,
    require_formal: bool = True,
) -> list[str]:
    """Verify that an audit attestation still describes the current source/framework."""
    issues: list[str] = []
    try:
        figure_mode = _v5_policy_declared(main)
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        return [f"无法从当前 State 判定 LaTeX 证明版本: {exc}"]
    expected_schema = "2.0.0" if figure_mode else "1.0.0"
    if str(report.get("audit_schema_version", "")) != expected_schema:
        if figure_mode:
            return ["latex_audit_report缺少当前v2 Figure审计证明Schema；请重新运行当前项目审计"]
        return ["latex_audit_report缺少v1审计证明Schema；请重新运行当前项目审计"]
    if str(report.get("status", "")).lower() != "passed":
        issues.append("latex_audit_report未通过")
    if require_formal and str(report.get("mode", "")) != "formal":
        issues.append("正式交付不得使用template_smoke审计证明")
    identity_issue = _proof_path_identity_issue(
        field="latex_audit_report.main", raw=report.get("main"),
        expected=main, latex_root=main.parent,
    )
    if identity_issue:
        issues.append(identity_issue)
    try:
        options = _v5_live_figure_options(main, report) if figure_mode else {}
        snapshot = source_bundle_snapshot(main, **options)
        current_source = snapshot["source_bundle_sha256"]
    except Exception as exc:  # noqa: BLE001
        return [f"LaTeX source bundle无法重建: {exc}"]
    if str(report.get("source_bundle_sha256", "")) != current_source:
        issues.append("LaTeX源码在审计后发生变化；latex_audit_report stale")
    if figure_mode and any(report.get(field) != snapshot[field]
                           for field in ("source_files", "source_file_count")):
        issues.append("v2 Figure审计报告的项目根源码清单已变化或缺失")
    if require_formal:
        try:
            issues.extend(formal_assembly_issues(main))
        except (OSError, ValueError) as exc:
            issues.append(f"正式全量装配无法核对: {exc}")
        project_root = main.resolve().parent.parent if main.resolve().parent.name == 'final_latex' else main.resolve().parent
        framework = framework_path or project_root / "模型论文框架.md"
        if not framework.is_file():
            issues.append("正式LaTeX证明缺少模型论文框架.md")
        else:
            recorded = str(report.get("framework_sha256", ""))
            if not recorded or recorded != sha256_file(framework):
                issues.append("模型论文框架在审计后发生变化；latex_audit_report stale")
        if not figure_mode:
            issues.extend(_claim_text_proof_issues(project=project, main=main, report=report))
    return issues


def write_compile_report(
    *,
    project: Path,
    main: Path,
    profile: str,
    engine: str,
    bibliography: str,
    sequence: Iterable[str],
    profile_config: Mapping[str, Any] | None = None,
    audit_report_path: Path | None = None,
    attestation_mode: str = "formal",
    bib_path: Path | None = None,
) -> dict[str, Any]:
    require_paper_write(main, template_smoke=attestation_mode == "template_smoke",
                        working_directory=project, report_path=project / "compile_report.yaml",
                        report_label="编译报告")
    project = project.resolve()
    main = main.resolve()
    pdf = project / f"{main.stem}.pdf"
    if not pdf.is_file():
        raise FileNotFoundError(pdf)
    source_issues: list[str] = []
    figure_options: dict[str, Any] | None = {}
    try:
        figure_mode = _v5_policy_declared(main)
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        figure_mode = True  # An unreadable policy must never fall back to v4.
        figure_options = None
        source_issues.append(f"无法从当前 State 判定 LaTeX 证明版本: {exc}")
    if figure_mode and figure_options is not None:
        try:
            figure_options = _v5_live_figure_options(main)
        except Exception as exc:  # noqa: BLE001 - persist a failed report
            figure_options = None
            source_issues.append(f"当前 B2 Figure 正式门无法重建: {exc}")
    try:
        if figure_options is None:
            raise ValueError("v5 Figure proof unavailable")
        snapshot = source_bundle_snapshot(main, bib_path=bib_path, **figure_options)
    except (OSError, ValueError) as exc:
        snapshot = {"source_bundle_sha256": None, "source_files": []}
        source_issues.append(f"LaTeX source bundle无法重建: {exc}")
    try:
        if figure_options is None:
            raise ValueError("v5 Figure proof unavailable")
        dependencies = recorded_input_snapshot(main, **figure_options)
    except (OSError, ValueError) as exc:
        dependencies = {"recorder": main.with_suffix(".fls").name,
                        "recorder_sha256": None, "actual_input_files": [],
                        "dependency_issues": [f"实际编译输入证明无法重建: {exc}"]}
    log_path = project / f"{main.stem}.log"
    log_status = inspect_log(log_path)

    audit_path = (audit_report_path or project / "latex_audit_report.yaml").resolve()
    audit_report: dict[str, Any] = {}
    audit_issues: list[str] = list(source_issues)
    if audit_path.is_file():
        audit_report = yaml.safe_load(audit_path.read_text(encoding="utf-8")) or {}
        audit_issues.extend(verify_audit_report(
            project=project,
            main=main,
            report=audit_report,
            require_formal=attestation_mode == "formal",
        ))
    elif attestation_mode == "formal":
        audit_issues.append("正式编译缺少latex_audit_report.yaml")

    status = "passed"
    if (
        not log_status["log_present"]
        or log_status["fatal_errors"]
        or log_status["unresolved_references"]
        or log_status["unresolved_citations"]
        or audit_issues
        or (attestation_mode == "formal" and dependencies["dependency_issues"])
    ):
        status = "failed"

    profile_config = profile_config or current_profile_config(profile)
    profile_hash = profile_fingerprint(profile_config) if profile_config is not None else None
    effective_sequence = list(sequence)
    override_used = uses_profile_override(
        profile_config,
        engine=engine,
        bibliography=bibliography,
        sequence=effective_sequence,
    )
    report = {
        "report_schema_version": "5.0.0" if figure_mode else "4.0.0",
        "status": status,
        "attestation_mode": attestation_mode,
        "profile": profile,
        "compile_profile_sha256": profile_hash,
        "engine": engine,
        "bibliography": bibliography,
        "sequence": effective_sequence,
        "profile_override_used": override_used,
        "main": main.relative_to(project).as_posix(),
        **snapshot,
        **dependencies,
        "compiled_from_source_sha256": snapshot["source_bundle_sha256"],
        "latex_audit_report": audit_path.relative_to(project).as_posix() if audit_path.is_relative_to(project) else str(audit_path),
        "latex_audit_report_sha256": sha256_file(audit_path) if audit_path.is_file() else None,
        "audit_status": str(audit_report.get("status", "missing")),
        "audit_issues": audit_issues,
        "log": log_path.relative_to(project).as_posix(),
        "log_sha256": sha256_file(log_path) if log_path.is_file() else None,
        "pdf": pdf.relative_to(project).as_posix(),
        "pdf_sha256": sha256_file(pdf),
        **log_status,
        "compiled_at": datetime.now(timezone.utc).isoformat(),
    }
    (project / "compile_report.yaml").write_text(
        yaml.safe_dump(report, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return report


def verify_compile_report(
    *,
    project: Path,
    main: Path,
    pdf: Path,
    report: Mapping[str, Any],
) -> list[str]:
    issues: list[str] = []
    try:
        figure_mode = _v5_policy_declared(main)
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        return [f"无法从当前 State 判定 LaTeX 证明版本: {exc}"]
    expected_schema = "5.0.0" if figure_mode else "4.0.0"
    if str(report.get("report_schema_version", "")) != expected_schema:
        if figure_mode:
            issues.append("当前 B2 Figure 策略缺少v5实际图像输入证明；请重新审计并编译")
        else:
            issues.append("旧compile_report缺少v4实际输入证明；可保留只读记录，但正式交付需重审并重新编译")
        return issues
    if str(report.get("status", "")).lower() != "passed":
        issues.append("compile_report未通过")
    if str(report.get("attestation_mode", "")) != "formal":
        issues.append("正式交付不得使用template_smoke编译证明")
    for field, raw, expected in (
        ("compile_report.main", report.get("main"), main),
        ("compile_report.pdf", report.get("pdf"), pdf),
    ):
        identity_issue = _proof_path_identity_issue(
            field=field, raw=raw, expected=expected, latex_root=main.parent,
        )
        if identity_issue:
            issues.append(identity_issue)
    try:
        figure_options = _v5_live_figure_options(main) if figure_mode else {}
        snapshot = source_bundle_snapshot(main, **figure_options)
    except Exception as exc:  # noqa: BLE001
        return [f"LaTeX source bundle无法重建: {exc}"]
    current_source = snapshot["source_bundle_sha256"]
    recorded_source = str(report.get("source_bundle_sha256", ""))
    compiled_source = str(report.get("compiled_from_source_sha256", ""))
    if not recorded_source or not compiled_source:
        issues.append("compile_report缺少source_bundle_sha256/compiled_from_source_sha256")
    elif current_source != recorded_source or current_source != compiled_source:
        issues.append("LaTeX source bundle已在编译后变化；当前PDF stale，必须重新编译")
    if figure_mode and any(report.get(field) != snapshot[field]
                           for field in ("source_files", "source_file_count")):
        issues.append("v5 Figure编译报告的项目根源码清单已变化或缺失")
    try:
        dependencies = recorded_input_snapshot(main, **figure_options)
    except (OSError, ValueError) as exc:
        issues.append(f"实际编译输入证明无法重建: {exc}")
    else:
        issues.extend(dependencies["dependency_issues"])
        for field in ("recorder", "recorder_sha256", "actual_input_files"):
            if report.get(field) != dependencies[field]:
                issues.append(f"实际编译输入证明 {field} 已变化或缺失；当前PDF stale")
        if report.get("dependency_issues") != []:
            issues.append("compile_report没有通过实际输入完整性核对")

    profile_name = str(report.get("profile", ""))
    current_profile = current_profile_config(profile_name)
    recorded_profile = str(report.get("compile_profile_sha256", ""))
    if current_profile is None:
        issues.append(f"compile_report引用未知编译profile: {profile_name}")
    elif not recorded_profile or recorded_profile != profile_fingerprint(current_profile):
        issues.append("编译profile定义已变化；当前PDF需要重新按当前profile编译")
    else:
        recorded_sequence = [str(item) for item in (report.get("sequence") or [])]
        expected_override = uses_profile_override(
            current_profile,
            engine=str(report.get("engine", "")),
            bibliography=str(report.get("bibliography", "")),
            sequence=recorded_sequence,
        )
        if bool(report.get("profile_override_used")) != expected_override:
            issues.append("compile_report的profile_override_used与实际engine/bibliography/sequence不一致")

    latex_project = main.parent.resolve()
    raw_audit = Path(str(report.get("latex_audit_report") or "latex_audit_report.yaml"))
    audit_path = raw_audit.resolve() if raw_audit.is_absolute() else (latex_project / raw_audit).resolve()
    try:
        audit_path.relative_to(latex_project)
    except ValueError:
        issues.append("compile_report绑定的latex_audit_report越出当前LaTeX工程")
    else:
        if not audit_path.is_file():
            issues.append("compile_report绑定的latex_audit_report不存在")
        else:
            current_audit_hash = sha256_file(audit_path)
            if current_audit_hash != str(report.get("latex_audit_report_sha256", "")):
                issues.append("latex_audit_report与compile_report绑定哈希不一致")
            audit_report = yaml.safe_load(audit_path.read_text(encoding="utf-8")) or {}
            issues.extend(
                verify_audit_report(
                    project=latex_project,
                    main=main,
                    report=audit_report,
                    require_formal=True,
                )
            )

    raw_log = Path(str(report.get("log") or f"{main.stem}.log"))
    log_path = raw_log.resolve() if raw_log.is_absolute() else (latex_project / raw_log).resolve()
    try:
        log_path.relative_to(latex_project)
    except ValueError:
        issues.append("compile_report绑定的编译日志越出当前LaTeX工程")
    else:
        current_log = inspect_log(log_path)
        recorded_log_hash = str(report.get("log_sha256", ""))
        if not log_path.is_file():
            issues.append("compile_report绑定的正式编译日志不存在")
        else:
            if not recorded_log_hash or sha256_file(log_path) != recorded_log_hash:
                issues.append("正式编译日志与compile_report绑定哈希不一致")
            for field in ("log_present", "fatal_errors", "unresolved_references", "unresolved_citations", "overfull_boxes"):
                if report.get(field) != current_log.get(field):
                    issues.append(f"compile_report记录的{field}与当前编译日志不一致")
            if current_log["fatal_errors"] or current_log["unresolved_references"] or current_log["unresolved_citations"]:
                issues.append("当前正式编译日志存在fatal error或未解析引用")

    if not bool(report.get("log_present")) or int(report.get("fatal_errors", 0) or 0) != 0:
        issues.append("compile_report没有有效的正式编译日志证明")
    if int(report.get("unresolved_references", 0) or 0) != 0:
        issues.append("compile_report存在未解析引用")
    if int(report.get("unresolved_citations", 0) or 0) != 0:
        issues.append("compile_report存在未解析文献引用")

    if not pdf.is_file():
        issues.append(f"编译PDF不存在: {pdf}")
    else:
        current_pdf = sha256_file(pdf)
        recorded_pdf = str(report.get("pdf_sha256", ""))
        if not recorded_pdf:
            issues.append("compile_report缺少pdf_sha256")
        elif current_pdf != recorded_pdf:
            issues.append("当前PDF哈希与compile_report不一致")
    return issues
