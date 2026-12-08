---
name: mathmodel-skill
description: 指导国赛、美赛、认证杯等数学建模项目。用于逐问审题、模型设计与审查、Python 或 MATLAB 求解、工作簿验收、证据绘图、论文及提交。
metadata:
  version: 11.6.4
  summary: 从原题、批准模型和实际工作簿推进建模与论文。
  triggers: [数学建模, 数模, CUMCM, 国赛, MCM, ICM, 电工杯, 认证杯, 审题, 问题分析, 建模思路, 建模方案, 模型比较, 完整求解, 全流程, 建模论文, 模型论文框架, 模型锁定, 模型审查, 算法流程, 伪代码, 数据预处理, 数据清洗, 主结果质量, 数值有效性, 结果分析, 结果深化分析, Python求解, MATLAB求解, MATLAB绘图, Python绘图, 可编辑机理图, draw.io, drawio, LaTeX, DOCX, 终审, 提交包]
---

# HSK 数学建模模块化工作流 v11.6.4

<!-- HSK_RUNTIME_ENTRY_CONTRACT_START -->
## 开始建模

资源根包含 `core/bootstrap.yaml` 和 `.codex-plugin/plugin.json`，安装镜像 `skills/mathmodel-skill/SKILL.md` 从上两级取资源。

按项目固定提交读 `core/bootstrap.yaml#startup_contract`，再按 `core/workflow_router.yaml` 的 `default_load` 读 `core/hsk_core_policy.md`。新项目按 `PROJECT_INSTRUCTIONS.md#web-app-start` 选 `v11_full_read`，已有项目沿用原约定。读齐适用原文即开始当前任务；跨会话恢复正式任务须重读整套规范和完整《模型论文框架.md》。

显式机器验收用 `scripts/resolve_runtime.py`，依次执行全部 `pre_delivery_gates`。诊断启动选择时同时传 `--candidate-startup-event` 和 `--source-commit`。
<!-- HSK_RUNTIME_ENTRY_CONTRACT_END -->
