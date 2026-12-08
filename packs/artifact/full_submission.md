# 打包竞赛提交物或完整复现材料

## 竞赛官方提交包

用当届题面或官方通知核对竞赛专项和 `config/competition_profiles.yaml` 的 `edition_rules`。补齐核验日期 `verified_at`、来源 `source`、文件清单 `submission_files`，状态为 `verified` 后打包。清单只要求最终 PDF 时，只选该 PDF 作为提交物。

```bash
python scripts/hsk_pack_submission.py . --mode official --competition <profile-or-alias> --output submission/submission.zip
```

## 完整复现包

用户要求完整复现、全套成果或内部归档时，按当前 State 和 `core/output_contract.yaml` 的 `scope_boundary`、`per_question`、`global_preprocessing`、`delivery_attestation`、`optional_metadata` 收集材料。

| 范围 | 收集内容 |
|---|---|
| 项目 | 当前《模型论文框架.md》、LaTeX 源码、最终 PDF、允许归档的题面和输入、正式图、可编辑机理图、已声明的源码依赖和必要复现说明 |
| 项目级预处理 | `preprocessing_decision=project_level` 时收集已验收的预处理三文件 |
| 每问基础 | 在同一 `问题X求解/` 收集主求解入口、主工作簿、绘图入口；分别按数值与绘图后端选代码 |
| 已要求深化 | Gate=`required` 时加收独立的 `问题X结果深化分析.py` 或 `qX_analysis.m` 及 `问题X结果深化分析.xlsx`。核对实际文件、当前状态和声明依赖 |
| 无需深化 | Gate=`not_required` 且理由非空时，只收本问基础三项及声明依赖。稳定性主张须有实际检验 |

主簿验收后冻结主入口和已声明依赖，深化用独立入口。旧项目按 `per_question.legacy_compatibility` 解读。用户明确要求完整复现包时，按需把 `run_info.json`、`result_manifest.yaml`、`matlab_figure_handoff.json` 放入 `internal_metadata/`。

```bash
python scripts/hsk_pack_submission.py . --mode reproducibility --output submission/reproducibility.zip
```

## 验收与交付

1. 核对主结果质量。要求深化的各问须通过 03B 质量与验收检查，处理完 `redo_required`；无需深化的各问核对记录理由。核对模型、工作簿、图、正文与框架的当前版本，完成适用的同步检查。
2. 算法分步或伪代码须对应模型、公式、命题或约束、实际代码和工作簿。无需算法展示时略去算法框。全文正文正式命题最多 4 个，各问合计、无超额豁免。P5+ 稳定 ID 可用于历史追踪，核心证明仍须完整可恢复。详见 `core/writing_reasoning_contract.yaml#proposition_governance`。
3. 核对正式 LaTeX 的 `latex_audit_report.yaml`、`compile_report.yaml` 和 `compiled_pdf`。打包器在 ZIP 内生成 `submission_manifest.yaml`，记录包类型、竞赛、核验日期、来源、允许清单和文件 SHA-256。
4. 按 resolver 返回顺序执行适用验收（见 [命令说明](../../scripts/README.md)）。`submission_package_validation` 优先读取 `artifacts.submission_package`；未声明且 `submission/` 恰好存在一个 ZIP 时选它，存在多个 ZIP 时须指定目标，没有候选时检查 `submission/submission.zip`。核对 ZIP、manifest、实际项目来源及最终 PDF，官方包比对核验清单，复现包比对材料表。通过后记录 `validated_submission_package`，交由用户提交。
