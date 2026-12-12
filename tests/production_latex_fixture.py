"""Real current numerical evidence for the two production LaTeX CI manuscripts."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

from tests.current_paper_fixture import prepare_current_paper

ROOT = Path(__file__).resolve().parents[1]
PROOF_PARAGRAPH = (
    "本步保留一个独立的必要推理单元：由前一步关系和当前定义域条件，"
    "可知对应中间量仍满足可行性要求，因此下一步变换仍具有合法输入。"
    "该段只用于形成足够长的正文证明，以真实验证普通正文流中的分页能力。"
)
MINIMAL_BODY = r"""\section{CI Attestation}
This synthetic CUMCM paper validates the formal HSK LaTeX delivery path. Its only citation uses the current bibliography interface~\cite{ci}, and the generated PDF is bound to the audited source and compile profile.
"""
LONG_PROOF = r"""\section{长核心证明渲染验证}

\begin{hskproposition}{长核心证明的正文可分页性}
\label{prop:long-core-proof}
若每一步推理都保持当前定义域与可行性条件，则完整核心证明应保留在正文，并允许跨页连续展开。
\end{hskproposition}

\begin{hskproof}
下面保留一组连续的必要推理单元，用于验证较长核心证明不依赖命题框整体同页，也不会因为篇幅而迁移到附录。

PROOF_PARAGRAPHS

最后一项关系写为
\begin{equation}
    x=\frac{b}{a}.
    \label{eq:long-proof-final}
\end{equation}
因而完整证明在保留全部必要推理后得到最终关系，命题得证。
\end{hskproof}

命题~\ref{prop:long-core-proof} 的完整证明已经在正文跨页展开，最终关系见式~\eqref{eq:long-proof-final}。
该维护夹具的参考文献接口见文献~\cite{proofci}。
"""


def prepare(root: Path, *, long_proof: bool = False) -> dict:
    """Keep the native compile subjects and bind the executed scalar result."""
    root = Path(root).resolve()
    final = root / "final_latex"
    (final / "config").mkdir(parents=True)
    shutil.copyfile(ROOT / "templates/latex/cumcm/hsk/config/preamble.tex",
                    final / "config/preamble.tex")
    body = MINIMAL_BODY
    if long_proof:
        paragraphs = "\n\n".join(PROOF_PARAGRAPH + r"\par\medskip" for _ in range(54))
        body = LONG_PROOF.replace("PROOF_PARAGRAPHS", paragraphs)
    main = final / "main.tex"
    main.write_text(
        "\\documentclass[withoutpreface]{cumcmthesis}\n\\input{config/preamble}\n"
        "\\begin{document}\n" + body + "\\printbibliography\n\\end{document}\n",
        encoding="utf-8", newline="\n",
    )
    citation = "proofci" if long_proof else "ci"
    title = "Long Core Proof Rendering Fixture" if long_proof else "Formal Delivery Attestation Fixture"
    (final / "references.bib").write_text(
        "@book{" + citation + ",\n  author = {HSK CI},\n  title = {" + title + "},\n  year = {2026}\n}\n",
        encoding="utf-8", newline="\n",
    )
    return prepare_current_paper(root, main)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--long-proof", action="store_true")
    arguments = parser.parse_args()
    prepare(arguments.project, long_proof=arguments.long_proof)
