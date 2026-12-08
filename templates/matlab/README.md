# MATLAB 绘图模板

按 [04 图证据](../../modules/04_figure_evidence.md) 核对本图实际使用的来源。每问绘图入口 `qX_plot.m` 放在 `问题X求解/`，例如 `q1_plot.m`。项目选 MATLAB 求解时，见[数值求解模板](../code/matlab/README.md)。

## 定位工作簿

```matlab
scriptPath = string(mfilename("fullpath"));
resultDir = string(fileparts(scriptPath));
solutionBook = fullfile(resultDir, "问题一求解结果.xlsx");
resultAnalysisBook = fullfile(resultDir, "问题一结果深化分析.xlsx");
```

主结果图读已验主簿。图中用到 03B 的场景、区间或对照时，读取已验分析簿；选定来源缺失，停止绘制该图。

## 实表读取

`q1_plot.m` 和 `data_process.m` 可独立读表。若用 `hsk_read_result_workbooks(location, problemName, requirements)` 检查工作簿，传入项目根和小问名，或传入小问目录和空问题名。空 `requirements` 枚举主簿工作表；显式指定 `solution` 或 `analysis` 时只检查对应来源。返回的 `solutionSheets`、`analysisSheets` 是实际查到的表名，未用来源为空数组。数值仍从已验表读取。

用 N×2 cell 列出精确表名和要求，表名非空、唯一且无首尾空格。以下名称换为实表表头。

```matlab
requirements.solution = {"逐时结果", struct( ...
    "headers", ["记录键", "时刻", "数值"], ...
    "key_header", "记录键", "numeric_headers", ["时刻", "数值"], ...
    "allow_missing_headers", "数值")};
books = hsk_read_result_workbooks(projectRoot, "问题一", requirements);
```

| 字段 | 使用条件 |
|---|---|
| `headers` | 必填。去首尾空格后按精确表头唯一匹配。 |
| `expected_columns` | 可选，与表头等长。正整数只检查位置变化，NaN 跳过该列位置检查。 |
| `key_header` | 指定本行记录键；检查非空且唯一，数值键保留原精度。 |
| `numeric_headers` | 从 `headers` 选数值字段，逐行检查有限实数。 |
| `allow_missing_headers` | 从数值字段中列出证据允许缺测的列。 |
| `missing_tokens` | 登记可作缺测的精确文本。有限数、Inf、复数不能作缺测标记。 |

已有 ASCII 表名的标量 struct 也可读取。已有整数 `key_column/numeric_columns` 必须先由成对的 `columns/headers` 映射到字段。例如 `columns=[1,3,5]` 对应上例三个表头，`numeric_columns=[3,5]` 即“时刻”“数值”，移动实际列后仍按表头取数。声明冲突、歧义和未知字段都会报错。已有 `robustness` 和 `analysis` 只能选一项；旧分析簿名仅在明确选择分析且标准文件缺失时只读查找并告警。

### 保留缺测和行序

保留 `readcell` 导入的行和原始顺序。NaN、missing 和空文本不能确定 Excel 单元格物理为空，尾行全缺测也要按字段核对；已验来源给出范围时按该范围取数。除空值和已登记的缺测标记外，数值字段须能解析为有限实标量。报错记工作簿、表、字段和**读入行号（含表头）**。[readcell](https://www.mathworks.com/help/matlab/ref/readcell.html)

存在时间或连续自变量的排序依据时，设 `sortByX=true`，填 `sortReason`，同步重排数值、键和读入行。重复 x 保留各条记录；NaN 处断线。示例横轴要求有限数值，日期、类别和多组轨迹分别按本题字段实例化。

## 选择绘图接口

新图先[按证据选图](../figure/chart_selection.md#按证据选图)。机理图按[绘制机理和推导图](../../modules/04_figure_evidence.md#绘制机理和推导图)确定所需几何精度。确需参考实例时，从 `assets/figure_assets.yaml` 的 `reference_index` 按证据结构或版面选择少量图片。

## MATLAB 配色与排版参数

在 `q1_plot.m` 或 `data_process.m` 的参数区设置当前图。创建对象、轴标签和 legend/colorbar 后调用一次 `apply_publication_style(fig, style)`，最后调本图的网格、坐标范围和个别对象字号。

| 参数 | 用法 |
|---|---|
| `seriesColors` | 显式填写有限实数 N×3 RGB，分量在 [0,1]；0–255 的 RGB 先除以 255。默认数组为空，单线至少一行，前后测量至少两行。 |
| `style` | 按需覆盖 `fontName`、`axesFontSize`、`labelFontSize`、`legendFontSize`、`colorbarFontSize`、`axesLineWidth`、`colorbarLineWidth`。数值均为有限正数。空字体名按本机 `listfonts` 选择候选，预览确认中文可读。 |
| `figurePosition` | 图窗的 `[left,bottom,width,height]`。 |
| `lineWidth / markerSize` | 数据线宽和标记大小，均为有限正数。 |
| `connectPoints / markerEvery` | 默认离散点；有连续或顺序关系再连线。正整数间隔只稀疏标记，完整数据仍决定线段。离散点全部显示，NaN 隔开的孤立值保留。 |
| `legendLocation` | 图例位置。线和点属于同一对象时共用一个图例项。 |
| `gridMode / axesBox` | 各填 `"on"` 或 `"off"`；开网格时脚本把网格放在数据后方。 |
| `xLimits / yLimits` | 空数组自动取范围；需要跨图比较时按证据给定可比的两端点。 |

单系列填 `seriesLabel / markerSymbol`，前后系列填 `seriesLabels / markerSymbols`，需要连线时再填 `seriesLineStyles`。用户的调整写回这些参数或基础排版后的局部设置。

### 独立运行与共享样式

单独复制 `qX_plot.m` 或 `data_process.m` 时，脚本内的排版函数即可运行，RGB 取自 `seriesColors`。使用共享实现时，`hsk_apply_scientific_style.m` 与 `hsk_publication_profile.m` 必须与入口版本配套；已找到共享函数但缺少配套文件或调用失败时修正依赖。

```matlab
spec = hsk_publication_profile();                    % 排版起点，palette 为空 struct
spec = hsk_publication_profile("journal_balanced");  % 显式选取候选 RGB
palette = hsk_apply_scientific_style(fig, "", style); % 只应用排版
```

需要沿用已选配色时，显式传入 `competition_high_contrast`、`journal_balanced` 或 `monochrome_print`，再把返回的 `palette.primary` 等 RGB 赋给相应图形对象。样式函数处理字体、字号和轴线；背景、色图和数据颜色由本图决定。每问基础三文件按[输出合同](../../core/output_contract.yaml)组织，只有 `required` 时追加深化代码和工作簿。

## 实际绘制与导出

面板用 `tiledlayout/nexttile`；可比坐标用 `linkaxes`。局部放大用 axes 和 `rectangle` 标范围，事件区用 `patch`。有真实空间网格时用 `imagesc/pcolor` 和 `contour`；有分箱依据时用 `histcounts2`；有第三个空间量时可用 `surf`。复杂图按需读[增强方式](../figure/figure_enhancement_patterns.md)。

默认保留可见图窗。人工确认并需要正式文件时，按[导出与裁切](../figure/chart_selection.md#导出与裁切)导出到项目级 `figures/`。以同一 Figure ID 核对文件、图注、正文和框架。确认导出前 `Export files` 留空。

## 三个示例的共同输入

把选中的片段加入本问绘图入口。显式设置可显示中文的 `fontName`、两个正数的画布尺寸 `figureSizeCm`，以及有限正数 `axesFontSize / labelFontSize / legendFontSize`。按各片段配置 `seriesColors`。图窗保留预览，正式图名写在论文图注。

### 按键比较前后测量

按记录键对齐前后两组同单位测量。每侧键非空、唯一，去首尾空格后两侧集合相同；`beforeValue / afterValue` 是各自与键等长的有限实数列向量。按 before 键填写 `displayNames`，两项 `phaseLabels` 写真实条件，`valueAxisLabel` 标单位。颜色至少两行，`connectorColor` 为一行 RGB，线宽和标记面积为正。若改展示次序，名称、键和两端测量一起重排。

```matlab
assert(numel(unique(beforeKey)) == numel(beforeKey) && ...
    numel(unique(afterKey)) == numel(afterKey), "配对键必须唯一");
[matched, afterRow] = ismember(beforeKey, afterKey);
assert(all(matched) && numel(beforeKey) == numel(afterKey), ...
    "两端必须是同一对象集合，不能静默取交集");
afterMatched = afterValue(afterRow);
n = numel(beforeKey);
fig = figure("Visible", "on", "Color", "w", "Units", "centimeters", ...
    "Position", [2, 2, figureSizeCm]);
ax = axes(fig); hold(ax, "on");
for i = 1:n
    plot(ax, [beforeValue(i), afterMatched(i)], [i, i], ...
        "Color", connectorColor, "LineWidth", connectorWidth, ...
        "HandleVisibility", "off");
end
hBefore = scatter(ax, beforeValue, (1:n)', pointSize, seriesColors(1,:), "filled", "Marker", "o");
hAfter = scatter(ax, afterMatched, (1:n)', pointSize, seriesColors(2,:), "filled", "Marker", "s");
set(ax, "YTick", 1:n, "YTickLabel", displayNames, "YDir", "reverse", ...
    "FontName", fontName, "FontSize", axesFontSize);
ylim(ax, [0.5, n + 0.5]);
xlabel(ax, valueAxisLabel, "FontName", fontName, "FontSize", labelFontSize);
legend(ax, [hBefore, hAfter], phaseLabels, "Location", "best", ...
    "Box", "off", "FontName", fontName, "FontSize", legendFontSize);
```

两端用不同形状区分。MATLAB 的 `scatter` 以面积解释 `pointSize`。[scatter](https://www.mathworks.com/help/matlab/ref/scatter.html)

### 绘制缺测断开的区间带

同一连续采样段内，`x / y / lower / upper` 是按同一键对齐的等长非空实数列向量，中心值与界限同单位。`x` 有限且严格递增；真实断档、不同轨迹、重启先按时间或段标识分开。保留允许的 NaN，拒绝 Inf。有效上下界成对且对应有效中心；仅区间缺测时保留中心线。用一行 RGB、正整数 `markerEvery`、[0,1] 内的 `bandAlpha` 和正的线宽、标记大小。给坐标与系列填真实名称和单位，并在图注说明区间类型与水平。

```matlab
assert(all(isfinite(x)) && all(diff(x) > 0), "x 必须有限且严格递增");
assert(isequal(isfinite(lower), isfinite(upper)), "区间两端须成对有效");
bandOK = isfinite(lower) & isfinite(upper);
assert(all(lower(bandOK) <= upper(bandOK)) && all(isfinite(y(bandOK))), ...
    "有效区间须有正确上下界和中心值");
first = find(bandOK & [true; ~bandOK(1:end-1)]);
last = find(bandOK & [~bandOK(2:end); true]);
fig = figure("Visible", "on", "Color", "w", "Units", "centimeters", ...
    "Position", [2, 2, figureSizeCm]);
ax = axes(fig); hold(ax, "on");
for k = 1:numel(first)
    rows = first(k):last(k);
    if numel(rows) >= 2
        fill(ax, [x(rows); flipud(x(rows))], ...
            [lower(rows); flipud(upper(rows))], seriesColors(1,:), ...
            "FaceAlpha", bandAlpha, "EdgeColor", "none", "HandleVisibility", "off");
    else
        plot(ax, [x(rows), x(rows)], [lower(rows), upper(rows)], ...
            "Color", seriesColors(1,:), "HandleVisibility", "off");
    end
end
finiteMask = isfinite(y);
finiteRows = find(finiteMask);
assert(~isempty(finiteRows), "没有可展示的中心值");
isolatedRows = find(finiteMask & ~[false; finiteMask(1:end-1)] & ...
    ~[finiteMask(2:end); false]);
markerRows = unique([finiteRows(1:markerEvery:end); finiteRows(end); isolatedRows]);
hLine = plot(ax, x, y, "Color", seriesColors(1,:), "LineWidth", lineWidth, ...
    "Marker", "o", "MarkerSize", markerSize, "MarkerIndices", markerRows);
set(ax, "FontName", fontName, "FontSize", axesFontSize);
xlabel(ax, xAxisLabel, "FontName", fontName, "FontSize", labelFontSize);
ylabel(ax, yAxisLabel, "FontName", fontName, "FontSize", labelFontSize);
legend(ax, hLine, seriesLabel, "Box", "off", ...
    "FontName", fontName, "FontSize", legendFontSize);
```

沿原行序分别寻找有效区间段。只有一个有效区间的段画竖线，中心值遇 NaN 断线，孤立中心也保留标记。[plot](https://www.mathworks.com/help/matlab/ref/plot.html) · [fill](https://www.mathworks.com/help/matlab/ref/fill.html)

### 绘制逐指标色限矩阵

`values` 是非空有限实数矩阵。各列用同一完整对象键及顺序；`methodLabels` 对应各行，`metricLabels / metricUnits` 对应各列。`metricLimits` 每行是该指标严格递增的上下限，覆盖显示值；同指标跨图沿用可比范围。本例用至少两行 RGB 的顺序色图；不同指标需发散或不同语义时，逐列选色或分图。图注说明每列颜色使用本指标的刻度。

```matlab
assert(~isempty(values) && isreal(values) && all(isfinite(values), "all"), ...
    "本简例需要非空有限原始值");
fig = figure("Visible", "on", "Color", "w", "Units", "centimeters", ...
    "Position", [2, 2, figureSizeCm]);
tiles = tiledlayout(fig, 1, size(values,2), "TileSpacing", "compact", "Padding", "compact");
for j = 1:size(values,2)
    limits = metricLimits(j,:);
    assert(all(isfinite(limits)) && limits(1) < limits(2), "需显式有效色限");
    assert(all(values(:,j) >= limits(1) & values(:,j) <= limits(2)), ...
        "色限不能静默截掉当前指标值");
    ax = nexttile(tiles);
    imagesc(ax, values(:,j));
    colormap(ax, seriesColors);
    caxis(ax, limits);
    set(ax, "XTick", [], "YTick", 1:size(values,1), ...
        "YTickLabel", methodLabels, "FontName", fontName, "FontSize", axesFontSize);
    xlabel(ax, metricLabels(j), "FontName", fontName, "FontSize", labelFontSize);
    cb = colorbar(ax);
    set(cb, "FontName", fontName, "FontSize", legendFontSize);
    set(cb.Label, "String", metricUnits(j), "FontName", fontName, "FontSize", labelFontSize);
end
```

此例的 `caxis` 设置当前坐标轴的颜色范围（兼容 R2021a）；数值保留原单位。[颜色映射范围](https://www.mathworks.com/help/matlab/ref/clim.html)
