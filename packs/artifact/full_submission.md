# Artifact Pack：提交与完整复现

按用途显式选择竞赛官方提交包或完整复现包。官方包按当届清单收集，复现包保存当前可复现材料。

## 1. 竞赛官方提交包

先核对当届题面／官方通知、`config/competition_profiles.yaml` 的 `edition_rules` 和对应 competition Pack。只有 `verification_status=verified` 且 `verified_at`、`source`、`submission_files` 齐全时，才自动生成官方包；缺项先补齐规则。

以 `edition_rules.submission_files` 为 allowlist。若仅要求最终 PDF，就只选该 PDF；项目中的代码、工作簿、数据、框架和内部材料按清单取舍。

```bash
python scripts/hsk_pack_submission.py . \
  --mode official \
  --competition <profile-or-alias> \
  --output submission/submission.zip
```

ZIP 自动写入 `submission_manifest.yaml`，记录包类型、竞赛 profile、规则核验时间与来源、allowlist 和实际文件 SHA-256。

## 2. 完整复现包

用户明确要求“完整复现包／全套成果／内部归档”时，执行：

```bash
python scripts/hsk_pack_submission.py . \
  --mode reproducibility \
  --output submission/reproducibility.zip
```

打包前读取当前 `core/output_contract.yaml` 的 `scope_boundary`、`per_question`、`global_preprocessing`、`delivery_attestation`、`optional_metadata` 原文，并结合 State 确定必需文件：

- 当前 `模型论文框架.md`、LaTeX 源码与最终 PDF；
- 允许归档的赛题、附件说明和实际输入数据；
- `preprocessing_decision=project_level` 时的数据预处理三文件；
- 每问的 current conditional layout；
- 正式图、可编辑机理图、已声明的源码 helpers 与必要复现说明。

新项目每问只用一个 `问题X求解/`，不另建平行数值目录。基础三文件始终收集：项目数值后端的主入口、主工作簿和绘图后端的入口。Gate=`required` 时再收集实际存在且 current 的 03B 两文件：同一数值后端的 `问题X结果深化分析.py` 或 `qX_analysis.m`，以及 `问题X结果深化分析.xlsx`；来源与已声明 bundle 保持一致。

Gate=`not_required` 且理由非空时，不追加 03B，不得为了凑固定结构伪造、补空或复制文件；此状态不表示稳健性、稳定性或替代算法一致性已经验证。主工作簿验收后冻结主入口及其声明源码依赖，深化分析使用独立入口。旧工作簿和目录按 Output 的 `per_question.legacy_compatibility` 只读解释，新包按当前条件清单收集。

## 3. 包级 provenance gate

打包后，助手按 resolver 返回的顺序执行 `submission_package_validation`，接口见 `scripts/README.md`。核对实际 ZIP、manifest、当前项目来源与 compiled PDF，并按包类型检查 verified allowlist 或完整复现材料。通过后记录 `validated_submission_package`，交付用户按赛事渠道提交。

ZIP 选择顺序：先用 `artifacts.submission_package`；未声明时，`submission/` 恰好存在一个 ZIP 就选它，存在多个 ZIP 时要求显式声明，没有候选时检查默认 `submission/submission.zip`。

正式 LaTeX 交付保持当前 `latex_audit_report.yaml + compile_report.yaml + compiled_pdf` 证明链。打包器生成 ZIP 和 manifest，包级 gate 验收实际内容。

## 4. 元数据边界

用户明确要求完整复现包且确有需要时，才生成 `run_info.json`、`result_manifest.yaml`、`matlab_figure_handoff.json`，统一放在 `internal_metadata/`。不得把这些文件塞入 `问题X求解/` 或 `数据预处理/`；每问条件清单和预处理三文件结构保持。

旧称“五文件合同”对应 Gate=`required`，不用于判断 `not_required` 项目缺件。内部检查表、复现元数据和审计／编译／提交 manifest 不机械写入论文正文；官方包仍按 verified allowlist 选择。

## 5. 助手提交前检查

1. 主结果质量门通过，Analysis Necessity Gate 有 current disposition：`required` 的 03B 质量与验收链通过且无 unresolved `redo_required`；`not_required` 的理由非空。
2. 当前模型、工作簿、Python／MATLAB 结果图、正文与框架一致，无 stale；适用的 LaTeX 证明链、同步及包级 gate 通过。
3. `Algorithm Trace` 的 `stepwise/pseudocode` 连接当前模型／公式／命题／约束、真实代码和工作簿证据；`not_needed` 不保留装饰性算法框。
4. 全文正文正式命题最多 4 个，全部小问合并计数，无超额豁免。P5+ 稳定 ID 可作历史追踪；核心证明仍须完整可恢复，详见 `core/writing_reasoning_contract.yaml#proposition_governance`。
