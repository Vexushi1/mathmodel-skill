# Python 科研绘图模板

科学判断统一由 [Module 04](../../../modules/04_figure_evidence.md) 定义。使用前，按项目固定版本取得本图适用的完整章节、模块前言和父段。Python 与 MATLAB 使用相同的选图、数据、布局、样式和验收规则；具体模式按需读取 [Figure Enhancement Patterns](../../figure/figure_enhancement_patterns.md)。

`q1_plot.py` 中的折线/散点只演示工作簿读取与绘图调用，图型由当前 Figure Contract 决定。

## 脚本与数据

- 全项目沿用已选 `plotting.backend`，数值求解后端独立。Python 每问使用 `问题X求解/qN_plot.py`；既有 MATLAB 项目继续使用原 `.m` 入口。
- 主图读取已核对的 `问题X求解结果.xlsx`；需要 03B 证据时，读取 Gate=`required` 且已验收的 `问题X结果深化分析.xlsx`。`not_required` 的理由留在框架，主图照常使用主结果。
- `project_level` 预处理图使用 `数据预处理/data_process.py`，读取已验收的 `数据预处理结果.xlsx`。其他底层数据按 Module 04 “按图中实际用量查来源”和“绘制项目级预处理图”选择实际来源；渲染只展示已有证据。
- 从实表填写工作表、精确唯一表头、单位、缺测和排序配置。保留缺测位置和断线；有真实排序依据时才启用排序。字段变化后重新读取并更新 Figure Contract，具体匹配规则见 Module 04“用工作簿生成数值图”。

## 可选函数

[figure_patterns.py](figure_patterns.py) 提供以下实现。按需复制所用函数到单文件 `qN_plot.py`，或登记实际依赖；沿用项目的源码交付及 hash/read-set 规则，无需新增必装包。

| 函数 | 用法与输入 |
|---|---|
| `box_with_raw_points` | 箱线与真实样本；jitter 仅调整横向显示位置。 |
| `line_with_recorded_interval` | 曲线与已记录上下界；保留 NaN 断线。 |
| `heatmap_with_real_boundary` | 已验收的二维网格与真实边界阈值；直接渲染原网格。 |
| `pareto_with_choice` | 已确认的 Pareto 候选与推荐点；前沿和推荐在上游确定。 |
| `small_multiples_lines` | 真实序列分面；比较量级时共享坐标，只比形态时按合同选择自由轴。 |
| `recorded_surface_3d` | 已验收的二维参数网格；第三维有数学/物理含义且二维投影不足时使用。 |
| `inset_with_grounded_limits` | 使用用户按真实数据选定的 ROI，在局部窗中绘制同源记录。 |
| `apply_publication_frame` | 图层、标签和图例建立后应用一次，再做局部覆盖；数据颜色由脚本显式设置。 |
| `export_after_visual_review` | 导出 PDF/SVG/PNG，默认 300 DPI，允许 150–600；人工确认另在现有框架记录。 |

其他图族（如空间场、网络和高密度散点）按[选图与排版](../../figure/chart_selection.md)选结构，可用 Matplotlib 的 `GridSpec`、`scatter`、`hexbin`、`pcolormesh`、`contour`、`Axes3D` 等实现，不要求每种图都有同名 helper。

## 预览与导出

1. 在参数区集中设置颜色、尺幅、单位、字体和图例。`FONT_FAMILY=None` 使用当前字体；中文标签应选择本机已安装且覆盖实际字符的字体族。
2. `q1_plot.py` 和 `data_process.py` 默认 `EXPORT_FILE=None`，只调用 `plt.show()` 供用户检查和调整。
3. 用户确认并需要正式文件时，再填写 `EXPORT_FILE` 并运行。该次运行先保存，再显示图窗；导出后检查实际文件的字体、图例和裁切。
4. 模板和导出 helper 先写临时文件，成功且非空后替换目标。缺字或保存失败时保留原文件，按报错修正后重试。
5. 按 Module 04 的“将批准图片写入论文”，用同一 Figure ID 更新实际图片、caption、hash 和正文引用；运行、人工确认和入文批准分别记实。

正式图的整体图名放在论文 caption，图内保留坐标、单位、图例和必要 panel label。运行依赖见 `requirements-plot-python.txt`，按绘图需要安装。
