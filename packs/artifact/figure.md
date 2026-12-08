# 绘图入口

先按 [04 绘图正文](../../modules/04_figure_evidence.md) 确认本图想说明什么、需要哪些实际来源。按这次动作读对应小节。

## 数值图

实际绘图使用项目根的 `plotting.backend`。Python 和 MATLAB 的每问入口分别为 `问题X求解/qX_plot.py`、`问题X求解/qX_plot.m`，可独立于主求解后端选择。项目级预处理图取已验收的 `数据预处理结果.xlsx`。主结果图取 `问题X求解结果.xlsx`。需要深化证据时再取已验收的 `问题X结果深化分析.xlsx`。多模型和同模型多算法比较保留工作簿中的真实检验编号及记录键。其他底层事实按 [04 的来源条款](../../modules/04_figure_evidence.md#按图中实际用量查来源) 处理。

新图先从[按证据选图](../../templates/figure/chart_selection.md#按证据选图)找到图族，读该节再决定是否分面或增加[局部放大等增强](../../templates/figure/figure_enhancement_patterns.md)。代码生成前核对实表、唯一表头、单位和记录键。读本项目已选的[Python 绘图接口](../../templates/plot/python/README.md)或[MATLAB 绘图接口](../../templates/matlab/README.md)对应部分。渲染入口使用已有结果，缺少必要比较或验证量时，按来源交回负责的计算阶段。

## 局部外观修改

按修改项取[配色与线型](../../templates/figure/chart_selection.md#配色与线型)、[字体与图例](../../templates/figure/chart_selection.md#字体与图例)、[面板与画布](../../templates/figure/chart_selection.md#面板与画布)或[导出与裁切](../../templates/figure/chart_selection.md#导出与裁切)。用当前图、原脚本和原数据映射，只改所需参数，重新查看成图。更换了源字段、单位、编码的统计量或比较对象时，转回[核对来源](../../modules/04_figure_evidence.md#按图中实际用量查来源)。

## 机理图

从当前获批模型和[机理图约定](../../templates/figure/mechanism_contract.md)找回对象、关系、方向和公式锚点，再按 [04 的机理图条款](../../modules/04_figure_evidence.md#绘制机理和推导图)选后端。选择可编辑 draw.io 后才读[输入格式](../../templates/figure/mechanism_drawio_spec.yaml)和[生成、预览与修改方法](../../templates/figure/mechanism_drawio_patterns.md)。查看最新渲染，先对照实际机制，再核查标签、连线和版面。数值着色、位置或线宽按相应工作簿追溯。

## 论文交接

记录静态核对、实际运行及人工审图进度。用同一图号在 `模型论文框架.md` 连通来源、脚本、已确认图片、图注和相邻正文。正式导出按需放在项目级 `figures/`，以导出后的实际文件复核裁切和引用。参见[成图修改](../../modules/04_figure_evidence.md#查看当前成图并处理修改)和[入文交接](../../modules/04_figure_evidence.md#将批准图片写入论文)。
