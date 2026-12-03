# Artifact Pack：图表

## 进入条件

用户要求结果图、敏感性图、鲁棒性图、多算法图、机理图或 Python/MATLAB 绘图代码时加载。通用规则的唯一权威为 `modules/04_figure_evidence.md`。先取得当前适用完整原文，再执行设计、准入、渲染和审查要求；本 Pack 提供入口与交接。

## 数据前置条件

数值图按 Figure Authority 的“正确顺序”“C 类”“分析图准入”确认真实数据源；项目级预处理图另读完整 B 类。`问题X求解结果.xlsx` 提供主结果；`问题X结果深化分析.xlsx` 仅在 Analysis Necessity Gate=`required` 且已实际验收时提供深化证据。底层原始数据或 `数据预处理结果.xlsx` 按当前 `preprocessing_decision` 与本图需要读取。

两类新增比较图按 `modules/03_result_analysis.md` 消费依 `core/user_execution_contract.yaml#result_handoff` 核对的 current `多模型检验`／`同模型多算法检验`。检验 ID 与真实记录键保留到数据读取；准入见 Figure Authority。

## Python / MATLAB 渲染规则

1. 按项目根 `plotting.backend` 选用 `templates/plot/python/` 或 `templates/matlab/`，取得相应接口说明。每问入口为 `问题X求解/qX_plot.py` 或 `问题X求解/qX_plot.m`，数值求解后端独立。
2. 按 Figure Authority 的 Scientific Figure Synthesis 从证据结构设计图，再选择 Rendering Profile、布局和增强。具体选图及增强实现见 `templates/figure/chart_selection.md`、`templates/figure/figure_enhancement_patterns.md`。
3. 生成代码前按“实表读取规则”核对实际工作簿、工作表、精确表头、单位和类型。渲染入口只展示当前证据。
4. 按完整 Publication Rendering Grammar 配置配色、排版和导出；按“图题、配色与风格”拟定论文 caption，记录静态交付、实际运行、人工确认与入文状态。

人工确认后，按需导出的正式图片放在项目级 `figures/`；图表合同、源数据、脚本、caption 与论文位置按“C 类”和“入文闭环”登记到 `模型论文框架.md`。每问文件集合见 `core/output_contract.yaml`。

## Portfolio 级质量门

进入论文前，取得完整 Figure Portfolio Scientific Quality Gate 与 Missing Scientific Evidence Check，检查结论覆盖、证据缺口、跨图一致性和重复表达。

## 信息效率与删除规则

图型、增强的准入和去留按 Figure Authority 的 Scientific Rendering Profiles、Figure Enhancement、Publication Rendering Grammar 与 Portfolio Gate 执行。保留能支持当前判断的表达。

## 机理图

先取得 Figure Authority 的完整 A 类，确认当前模型、数值/非数值分流、后端、monochrome-first 样式与交付状态。选择 draw.io 后读取 `templates/figure/mechanism_contract.md` 与 `templates/figure/mechanism_drawio_spec.yaml`；实际生成或返修时读取 `templates/figure/mechanism_drawio_patterns.md`。

按 A 类依次完成结构检查、最新预览、语义与视觉审查，再按需导出和登记；没有查看最新渲染预览时不得登记为 `approved_figures`。
