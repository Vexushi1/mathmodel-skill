#!/usr/bin/env python3
"""Create a new editable paper from the shared HSK skeleton and actual contest facts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile

from prepare_cumcm_class import patch_cumcm_class
from resolve_workflow import COMPETITION_PATH, ROOT, competition_profile, load_yaml, paper_template
from validate_template_manifest import validate_template_manifest


# Translations of authoring headings, in the order chosen by the shared source files.
# Body text is authored for the actual question. Chinese example models are not draft findings.
HEADINGS_EN = {
    "问题重述": "Problem Statement", "问题背景": "Background", "问题提出": "Objectives",
    "问题分析": "Problem Analysis", "问题一的分析": "Analysis of Question 1",
    "问题二的分析": "Analysis of Question 2", "模型假设": "Assumptions", "符号说明": "Notation",
    "数据预处理": "Data Preparation", "数据问题与处理必要性": "Data Quality",
    "处理方法与验证": "Processing and Verification", "模型准备": "Model Preliminaries",
    "共享机理与基础关系": "Common Mechanisms", "公共判定关系或约束来源": "Shared Constraints",
    "问题一模型建立及求解": "Model and Solution for Question 1",
    "问题二模型建立及求解": "Model and Solution for Question 2",
    "问题三模型建立及求解": "Model and Solution for Question 3",
    "优化模型的建立": "Model Formulation", "扩展模型的建立": "Extended Model",
    "模型求解": "Solution Method", "模型求解结果与分析": "Results and Analysis",
    "模型的评价与推广": "Model Evaluation", "模型的优点": "Strengths",
    "模型的不足与改进方向": "Limitations and Improvements",
}
ENGLISH_LAYOUT = r"""
\renewcommand{\abstractname}{Abstract}
\renewcommand{\figurename}{Figure}
\renewcommand{\tablename}{Table}
\renewcommand{\appendixname}{Appendix}
\renewcommand{\contentsname}{Contents}
\renewcommand{\thesection}{\arabic{section}}
\renewcommand{\thesubsection}{\arabic{section}.\arabic{subsection}}
\renewcommand{\keywords}[1]{\par\noindent\textbf{Keywords:} #1}
"""


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def adapt_english(root: Path, main: Path) -> None:
    write(root / "config/metadata.tex", "\\title{Mathematical Modeling Report}\n")
    preamble = root / "config/preamble.tex"
    text = preamble.read_text(encoding="utf-8").replace("{命题}", "{Proposition}").replace("证明：", "Proof.")
    write(preamble, text + ENGLISH_LAYOUT)
    write(root / "frontmatter/abstract.tex",
          "\\begin{abstract}\n% Summarize the question, method and actual findings here.\n"
          "\\keywords{Enter keywords here}\n\\end{abstract}\n")
    for path in sorted((root / "sections").glob("*.tex")):
        if path.name == "10_ai_tool_statement.tex":
            continue
        headings = re.findall(r"^(\\(?:sub)*section)\{([^{}]+)\}", path.read_text(encoding="utf-8"), re.M)
        if not headings:
            raise ValueError(f"missing source headings in {path.name}")
        lines = []
        for command, label in headings:
            if label not in HEADINGS_EN:
                raise ValueError(f"no English label for {path.name}: {label}")
            lines.append(f"{command}{{{HEADINGS_EN[label]}}}\n")
        write(path, "\n".join(lines))
    text = main.read_text(encoding="utf-8").replace("title={参考文献}", "title={References}")
    write(main, text)
    write(root / "references.bib", "% Add the sources actually cited in the paper.\n")


def instantiate(destination: Path, *, competition=None, edition=None, language=None, appendix=False) -> dict:
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError(f"destination already exists: {destination}")
    profiles = load_yaml(COMPETITION_PATH)
    state = destination.parent / "state/project_state.yaml"
    payload = load_yaml(state) if state.is_file() else {}
    if not isinstance(payload, dict) or not isinstance(payload.get("project", {}), dict):
        raise ValueError("project State must contain a mapping of project facts")
    record = payload.get("project", {})
    if record.get("competition") is not None and not isinstance(record["competition"], str):
        raise ValueError("project competition must be a name")
    recorded = record.get("competition")
    recorded_edition = record.get("competition_edition")
    if competition and recorded and str(competition).casefold() != str(recorded).casefold():
        explicit = competition_profile(competition, profiles)[0]
        if not explicit or explicit != competition_profile(recorded, profiles)[0]:
            raise ValueError("requested competition differs from the project State")
    if edition and recorded_edition and str(edition) != str(recorded_edition):
        raise ValueError("requested edition differs from the project State")
    competition = recorded or competition
    edition = str(recorded_edition or edition or "")
    if edition and not re.fullmatch(r"[0-9]{4}", edition):
        raise ValueError("edition must be a four-digit year")
    template = paper_template(competition, profiles, edition)
    language = language or template["language"]
    if language not in {"en", "zh-CN"}:
        raise ValueError(f"unsupported draft language: {language}")
    profile = profiles["profiles"].get(template["contest_profile"], {})
    rules = profile.get("edition_rules", {})
    verified = template["edition_rules_verified"]
    national = template["contest_profile"] == "cumcm" and verified
    if national and language != template["language"]:
        raise ValueError("draft language conflicts with the verified CUMCM paper profile")
    ai_required = national and rules.get("ai_disclosure") == "required_used_or_not_used_before_references"
    appendix_required = bool(national and rules.get("paper", {}).get("appendix_required"))
    template_root = ROOT / template["directory"]
    errors = validate_template_manifest(ROOT / template["manifest"])
    if errors:
        raise ValueError("shared template is incomplete: " + "; ".join(errors))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".hsk-paper-", dir=destination.parent) as temporary:
        draft = Path(temporary) / "draft"
        draft.mkdir()
        for subdir in ("config", "frontmatter", "sections", "appendices"):
            shutil.copytree(template_root / subdir, draft / subdir)
        source_main = ROOT / template["entrypoint"]
        main = draft / source_main.name
        shutil.copyfile(source_main, main)
        shutil.copyfile(template_root / "references.bib", draft / "references.bib")
        cls = draft / "cumcmthesis.cls"
        shutil.copyfile(template_root.parent / "cumcmthesis/cumcmthesis.cls", cls)
        patch_cumcm_class(cls)
        main_text = main.read_text(encoding="utf-8")
        for active, slot in ((ai_required, "sections/10_ai_tool_statement"),
                             (appendix_required or appendix, "appendices/appendices")):
            token = f"\\input{{{slot}}}"
            if main_text.splitlines().count(token) != 1:
                raise ValueError(f"shared template lost active slot {slot}")
            if not active:
                main_text = main_text.replace("\n" + token + "\n", "\n% " + token + "\n")
        write(main, main_text)
        if not ai_required:
            heading = "AI Use Disclosure" if language == "en" else "AI 使用说明"
            write(draft / "sections/10_ai_tool_statement.tex",
                  f"\\section*{{{heading}}}\n% Complete from the applicable contest rules and actual use.\n")
        if not appendix_required:
            heading = "Appendix" if language == "en" else "附录"
            write(draft / "appendices/appendices.tex",
                  f"\\begin{{appendices}}\n\\section*{{{heading}}}\n% Add actual supporting material.\n\\end{{appendices}}\n")
        if language == "en":
            adapt_english(draft, main)
        # Preserve the selection in an existing compiled source even for drafts without State.
        metadata = draft / "config/metadata.tex"
        context = {"competition": competition, "edition": edition or None, "language": language,
                   "edition_rules_verified": verified, "template": template["manifest"]}
        write(metadata, "% Paper context: " + json.dumps(context, ensure_ascii=True) + "\n"
              + metadata.read_text(encoding="utf-8"))
        if destination.exists() or destination.is_symlink():
            raise ValueError(f"destination appeared during creation: {destination}")
        draft.rename(destination)
    return {**template, "language": language, "edition": edition or None,
            "edition_rules_verified": verified, "status": "draft",
            "ai_disclosure_active": ai_required, "appendix_active": bool(appendix_required or appendix),
            "main": str(destination / source_main.name)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--competition")
    parser.add_argument("--edition")
    parser.add_argument("--language", choices=["en", "zh-CN"])
    parser.add_argument("--appendix", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(instantiate(**vars(args)), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
