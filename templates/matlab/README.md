# HSK MATLAB 科研绘图模板（当前活动模板）

本目录提供实表读取、绘图与预览接口。先取得 `modules/04_figure_evidence.md` 中当前动作适用的完整原文；主求解与深化模板位于 `templates/code/matlab/`，按 User Execution Authority 使用。

每问唯一绘图入口为 `q{x}_plot.m`，问题一实例为 `q1_plot.m`，与主求解脚本、主工作簿及条件存在的 03B 脚本/工作簿同处 `问题X求解/`。

## 路径

```matlab
scriptPath = string(mfilename("fullpath"));
resultDir = string(fileparts(scriptPath));
solutionBook = fullfile(resultDir, "问题一求解结果.xlsx");
resultAnalysisBook = fullfile(resultDir, "问题一结果深化分析.xlsx");
```

先按 Module 04 的“按图中实际用量查来源”核对 current 工作簿。`solutionBook` 是主结果图的必需事实源；`resultAnalysisBook` 只在 Figure Contract 实际引用已验收 03B evidence 时读取。脚本选定分析工作簿为 source 后，缺失即报错，不回退主工作簿。

## 实表读取

字段定位采用精确表头唯一匹配。允许登记期望列号作为结构漂移警告，禁止模糊匹配、别名猜测、相似字段回退和自动改变语义映射。

### 可选 reader 的调用与兼容

`hsk_read_result_workbooks(location, problemName, requirements)` 是可选 helper，不是每问必须携带的新增文件；`q{x}_plot.m` 与 `data_process.m` 继续独立读取各自的实际工作簿。`location` 可为项目根目录，此时指定 `problemName`；也可为 `问题X求解/`，此时传入空 `problemName`。

空 `requirements` 只检查主工作簿存在并枚举其工作表；显式声明后只检查所用的 `solution` / `analysis`。未使用的 `books.solutionSheets` / `books.analysisSheets` 返回空 string 数组，路径字段仍保留，不代表文件已存在或已经验收。声明 `analysis` 后文件缺失必须报错，不回退主结果。历史 `robustness` 仍映射分析来源，但与 `analysis` 同时出现时报歧义；历史分析文件名只在明确使用分析且标准文件缺失时只读兼容并告警。旧工作簿沿用原接口；移除兼容路径前须说明迁移办法。

工作簿内用 N×2 cell 声明 `{精确工作表名, 要求}`，支持中文表名；表名非空、唯一且不含首尾空白。旧版以 ASCII 工作表名作字段的标量 struct 仍可读。每个工作表的要求是标量 struct，只有 `headers` 必填：

| 字段 | 作用 |
|---|---|
| `headers` | 非空、无重复的精确表头文本；只规范化首尾空白 |
| `expected_columns` | 可选、与 headers 等长；正整数仅用于位置告警，NaN 表示不检查位置 |
| `key_header` | 可选、属于 headers 的单个表头；检查记录键非空且唯一；省略或空字符串表示不声明键 |
| `numeric_headers` | headers 的子集；逐行检查有限实数或该字段允许的缺测 |
| `allow_missing_headers` | numeric_headers 的子集；仅这些数值字段允许缺测 |
| `missing_tokens` | 可选的精确文本缺测标记；用于数值字段，首尾空白规范化，不猜测 NA/NaN 等含义；不能把有限数、Inf 或复数声明为缺测 |

新写法示例，表名和字段名必须替换成 accepted 工作簿的实际名称：

```matlab
requirements.solution = {"逐时结果", struct( ...
    "headers", ["记录键", "时刻", "数值"], ...
    "key_header", "记录键", "numeric_headers", ["时刻", "数值"], ...
    "allow_missing_headers", "数值")};  % 仅当该字段的证据合同确实允许缺测
books = hsk_read_result_workbooks(projectRoot, "问题一", requirements);
```

旧写法仍可读，但整数必须能通过 `columns` 和 `headers` 声明映射：

```matlab
requirements.solution = {"逐时结果", struct( ...
    "headers", ["记录键", "时刻", "数值"], "columns", [1, 3, 5], ...
    "key_column", 1, "numeric_columns", [3, 5])};
```

这里的第 3、5 列先映射为“时刻”“数值”，再按真实唯一表头读取；移动列不改变绑定。`columns` 不再锁定实际列位置。旧整数缺少声明映射、存在歧义、新旧位置/角色声明不一致或未知配置字段均报错；不能直接用旧列号读取，也不静默忽略冲突。`key_header` 可单独使用；把它同时列为 numeric_headers 时还会接受数值检查。该 helper 只验证要求，不排序或返回重组后的数值数组。

### 缺测、读入行与证据保全

数值 NaN、导入 missing、字符串缺测和空值只能说明当前导入表示，不能证明原 Excel 单元格物理为空。`readcell` 的默认 used range 已处理无数据首尾区域；reader 和独立绘图入口不再根据“转换后全 NaN”自动裁尾或删行，纯空白文本也不据此整行丢弃。难以判定的尾行保留并按字段合同处理；需要精确范围时使用已验收数据明确给出的范围，不猜测数据边界。[readcell](https://www.mathworks.com/help/matlab/ref/readcell.html)、[missing](https://www.mathworks.com/help/matlab/ref/missing.html)

允许的数值缺测保留位置；绘图时保留 NaN 间断，不删除缺测点后跨缺口连线。文本先规范化首尾空白，空文本按缺测处理；其他文本只有在明确 missing_tokens 中才作缺测，否则必须能解析为有限实数；Inf、复数和非标量报错。记录键不能缺测或重复，数值键不能用有限显示精度舍入后判重。报错包括工作簿、工作表、字段和**读入行号（含表头）**，不把默认导入偏移猜作 Excel 绝对行号。该检查不替代 accepted 状态验证，也不重新清洗、补算或改写工作簿。

两个独立入口默认保留源记录顺序。只有当前证据确有连续自变量/时间排序语义时，才显式设置 `sortByX=true` 并填写 `sortReason`；同一排序同时作用于数值、键和读入行。重复 x 不自动聚合或猜测组别。此数值曲线示例要求有限 x；datetime、类别横轴和多组轨迹应按真实字段另外实例化。

## 选择绘图接口

新图从[按证据选图](../figure/chart_selection.md#按证据选图)选择图族；只改色、线宽或图例时直接调整本脚本的对应参数。制作纯机理图时读[绘制机理和推导图](../../modules/04_figure_evidence.md#绘制机理和推导图)，再选所需几何精度和工具。

## MATLAB 配色与排版参数

版式与颜色按[选图与排版](../figure/chart_selection.md)对应小节选择。以下说明 MATLAB 接口。

共享 helper 将“可选配色配置”和“基础排版”拆成两个职责：

```matlab
spec = hsk_publication_profile();  % spec.palette 是没有字段的 struct()
spec = hsk_publication_profile("journal_balanced");  % 显式取得一组候选 RGB
% 两种调用都只返回配置，不修改 figure。

% 图形对象、坐标标签、legend/colorbar 创建完成后调用一次：
palette = hsk_apply_scientific_style(fig, "", style);  % 只排版，返回 struct()
% 不需要排版覆盖时，可省略 style；省略 profile 也不会选择配色。
```

`hsk_publication_profile.m` 是可选配色与基础排版配置的共享 registry，不是 Figure Authority：它不读取工作簿、不创建 figure、不选择图型、legend/layout、坐标范围或导出策略。`hsk_apply_scientific_style.m` 消费基础排版配置，选择本机字体并设置字号、轴线与框架；它不设置数据颜色、背景色、`ColorOrder` 或 colormap。颜色由实例脚本显式赋给对应绘图对象。

旧的 `competition_high_contrast`、`journal_balanced`、`monochrome_print` 保留为显式候选，不按对象数或竞赛名称自动选择。显式 profile 仍提供 `palette.primary / comparison / positive / accent / secondary / focus / context / neutral`、`palette.series` 和旧 `brightBlue / vividRed / ...` 别名；这些兼容角色不替用户决定当前对象的语义映射。空 profile 的 palette 为没有字段的 `struct()`，不能继续访问 `palette.primary` 等字段；profile helper 的外层 `spec` 仍保留基础排版配置。

### 旧无参取色调用迁移

旧项目若需要保留原来的颜色，在已有 `fig` / `hLine` 且标签和图例齐备后，把无 profile 的调用改为显式候选：

```matlab
% 旧：palette = hsk_apply_scientific_style(fig);  然后使用 palette.primary
palette = hsk_apply_scientific_style(fig, "competition_high_contrast");
set(hLine, "Color", palette.primary);
```

这只是保留旧颜色的兼容写法。新实例在脚本头部填写当前图的 `seriesColors`，然后调用空 profile 的基础样式即可。不要在原样式调用之外再追加一次；应替换原调用，局部覆盖仍放在其后。

### 脚本头部视觉参数

`q1_plot.m` 与 `data_process.m` 将当前图的可调项集中在第 0 节。下表说明已有脚本参数，不增加 Figure Contract 必填表：

| 参数 | 当前接口与作用 |
|---|---|
| `seriesColors` | 无默认色板，初始为 `zeros(0, 3)`；实例化时填写有限实数 N×3 RGB，分量属于 `[0,1]`，不得留空或自动循环补色。当前 q1 示例至少 1 行，前后对比示例至少 2 行；使用 0–255 RGB 时先除以 255 |
| `style` | 小型标量 struct，仅覆盖基础字号、字体与轴线宽；字段见下文 |
| `figurePosition` | 当前图窗的 `[left, bottom, width, height]`，按标签长度和版面调整 |
| `lineWidth` / `markerSize` | 数据线宽与标记大小，均为有限正数；不同于 `style.axesLineWidth` 的坐标轴线宽 |
| `markerEvery` | 正整数；有连续线时每隔若干记录显示 marker，线仍使用完整 x/y 数据，NaN 隔开的孤立有效点额外保留；按每个系列的实际线型判断，无连接线时显示全部点 |
| `connectPoints` | 默认 `false`，用离散点表达；只有真实连续或顺序关系需要连接时改为 `true`，数值编码的类别不自动连线 |
| `legendLocation` | 当前图例位置，不通过添加重复对象凑图例 |
| `gridMode` / `axesBox` | 各为 `"on"` 或 `"off"`；在基础样式之后设置当前图的网格与边框；启用网格时入口同步将 `Layer` 设为 `"bottom"`，使网格位于数据后方 |
| `xLimits` / `yLimits` | 空数组表示 MATLAB 自动范围；需要固定范围时显式填写两端点，按证据决定比较图是否共用范围 |

`q1_plot.m` 的对象名和标记由 `seriesLabel` / `markerSymbol` 设置；`data_process.m` 使用 `seriesLabels` / `markerSymbols`，连接前后曲线时再使用 `seriesLineStyles`。`connectPoints` 不排序或删记录，仍遵守前述 `sortByX` / `sortReason` 合同。稀疏 marker 只减轻遮挡，不对完整曲线抽样，不越过 NaN 缺口；线和点属于同一对象，只保留一个对象图例。

第三参 `style` 支持 `fontName`、`axesFontSize`、`labelFontSize`、`legendFontSize`、`colorbarFontSize`、`axesLineWidth`、`colorbarLineWidth`。只填写需要覆盖的字段，省略字段使用 helper 的排版起点；`fontName=""` 使用本机字体候选，其余字段须为有限正实数，未知字段会报错。脚本中现有字号、画布与线宽只是可调起点，不是所有图必须满足的固定规格。

共享字体候选来自 `hsk_publication_profile().typography.cjk_font_candidates`，支持 Microsoft YaHei UI、微软雅黑、黑体和 Noto Sans SC 等明确名称变体，按 `listfonts` 返回的实际名称设置属性；独立入口保留同序列的自包含 fallback。显式 `fontName` 优先。候选命中只是字体选择，中文可读性仍须在实际环境看图确认；没有 CJK 候选时的通用字体回退不代表出版预览通过。

调用顺序为：创建图形对象、标签、legend/colorbar → `apply_publication_style(fig, style)` 一次 → 当前图的局部覆盖。入口中的该 local wrapper 负责选择共享 helper 或单文件 fallback；直接调用共享接口时使用 `hsk_apply_scientific_style(fig, "", style)`。网格、边框、坐标范围及个别对象字号放在局部覆盖阶段；不要把它们加成未支持的 `style` 字段，也不要在手调之后再次套用基础样式。heatmap、3D、polar 等按当前图保留必要空间参照。

实例化时填写 accepted 工作簿的来源、精确表头、键、单位和 `seriesColors`，保留既有缺测与排序语义。按 Module 04 完成静态检查、用户运行与外观确认；用户调整的设置写回脚本参数区或基础样式后的局部覆盖。

入文时按同一 Figure ID 同步实际文件、caption、邻近正文引用和框架登记。未导出时 `Export files` 留空；静态检查不自动加入 `artifacts.approved_figures`。图不清楚时按实际需要取[增强方式](../figure/figure_enhancement_patterns.md)。

### 论文 Figure 视觉参考索引

当图型选择或布局确实需要视觉对照时，使用 `assets/figure_assets.yaml#reference_index` 先按 Evidence Structure、publication pattern 或 layout need 取得少量 asset key，再加载这些 key 对应的 `path/paths`。不得预加载整个图集，也不得把示例图的颜色、legend、面板数量或统计图型当成规则。最终视觉结构仍由 Figure Contract 与 Module 04 决定。

### Standalone project compatibility

项目正式接口保持 `core/output_contract.yaml` 的 conditional per-question layout：基础三文件；Gate=`required` 时追加 03B 两文件。Gate=`required` 的 total=5 兼容路径仍对应历史“每问五文件”接口；该术语不得解释为 Gate=`not_required` 的无条件默认。共享 style helper/profile helper 仍不是必须复制到每问目录的额外产物，不新增第六个必交文件。

使用共享实现时，`hsk_apply_scientific_style.m` 与 `hsk_publication_profile.m` 应来自同一版本，并与当前入口脚本配套；不要混用 MATLAB path 中残留的旧 helper。入口发现共享 style helper 后会直接调用它，缺少配套 profile helper、混用旧签名或共享调用出错时不会静默改走 fallback。

只把单个 `qX_plot.m` / `data_process.m` 带到独立项目目录、共享 style helper 不可见时，脚本内最小 local fallback 负责字体、字号和基础框架。它使用同一 `style` 接口，不提供或复制配色 registry，不隐式选择高对比颜色；图的数据 RGB 仍来自头部 `seriesColors`，无需新增 helper 必交文件。

## 实际绘制与导出

使用 `tiledlayout`、`nexttile` 管理面板，`linkaxes` 同步可比范围，`text` 写末端标签。局部放大用显式 axes、`rectangle` 标范围，必要时用 `annotation` 连接总览；事件背景可用 `patch`。真实网格可用 `imagesc` / `pcolor` 及 `contour`，二维密集点可按既定分箱用 `histcounts2`，第三维确有意义时考虑 `surf` 配 `contour`。数据和样式取自当前图；边界、阈值、前沿与区间来自已经核验的来源。

默认保留可见图窗。人工确认并需要正式文件时，按[导出与裁切](../figure/chart_selection.md#导出与裁切)导出到项目级 `figures/`，用当前文件核对图号、正文和框架的登记。执行交付检查的入口见 `scripts/README.md`。

## 三个示例的共同输入

先按上述实表读取规则取得数据，把选中片段放入现有绘图入口。`seriesColors` 由当前脚本明确提供为 N×3 RGB：配对片段至少两行，趋势片段至少一行，矩阵片段至少两行连续色图；值须为有限实数且在 `[0,1]`。SCI/Nature 风格只能作为候选参考，不能替代顺序、发散或类别语义。`figureSizeCm` 为两个有限正数组成的行向量；`axesFontSize`、`labelFontSize`、`legendFontSize` 均为显式配置的有限正数。`fontName` 为用户本机可用、支持当前中文标签的非空字体名，统一传给坐标轴、轴标签、图例和 colorbar；不依赖 MATLAB 默认字体，也不在片段末尾调用 helper 覆盖用户设置。所有片段保留可见图窗，无整体 title/sgtitle，不自动导出或关闭。

### 按键比较前后测量

前置字段：`beforeKey / afterKey` 为非空字符串列向量，每项已经首尾空白规范化且非空、无 missing；`beforeValue / afterValue` 为同单位有限实数列向量，分别与各自键等长。`displayNames` 是与 `beforeKey` 等长、同顺序的真实对象名；`phaseLabels` 是两个非空真实条件名，`valueAxisLabel` 含指标和单位。`connectorColor` 为一行合法 RGB，`connectorWidth / pointSize` 为显式有限正数，`pointSize` 是 scatter 的面积参数。若要改变显示次序，同一展示索引必须同步作用于名称、before 键值及按键匹配后的 after 值。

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


两端用不同 marker 辅助颜色辨识；`pointSize` 调节标记面积，而不是直径。[MATLAB scatter](https://www.mathworks.com/help/matlab/ref/scatter.html)

### 绘制缺测断开的区间带

前置字段：`x / y / lower / upper` 为非空、等长、同键同顺序的实数列向量，中心值和上下界使用相同单位；`x` 有限且严格递增，缺测行按合同保留，`y / lower / upper` 中允许的缺测为 NaN，Inf 已由 reader 拒绝。片段针对一个已确认的连续采样段；若真实时间中存在断档、不同轨迹或重启段，必须按 accepted 的时间／段标识先分段调用，不能仅凭邻接行推断连续。上下界成对存在，每个有效区间须有当前中心值；中心值存在而区间缺测时，保留主线并断开区间带。`markerEvery` 为有限正整数，`bandAlpha` 为 `[0,1]` 内的有限实数，`lineWidth / markerSize` 为有限正数；`xAxisLabel / yAxisLabel` 含真实指标和单位，`seriesLabel` 为真实对象名。caption 说明区间是 CI、PI、分位区间还是其他已验收范围及其水平。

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


这里 `bandOK` 只寻找原行序列中连续有效的区间段，不生成压缩后的跨缺口序列；孤立区间绘为竖线，不假造带宽。`plot` 保留 `y` 的 NaN 行产生断线，`MarkerIndices` 只改变 marker 位置；缺测之间或端部的孤立有限点强制进入 `markerRows`，避免没有线段且被稀疏标记隐藏。[MATLAB plot](https://www.mathworks.com/help/matlab/ref/plot.html)、[Line properties](https://www.mathworks.com/help/matlab/ref/matlab.graphics.chart.primitive.line-properties.html)、[fill](https://www.mathworks.com/help/matlab/ref/fill.html)

### 绘制逐指标色限矩阵

前置字段：`values` 为非空有限实数二维矩阵，所有列使用同一完整对象键和行序，不能按各表行号拼接或静默取键交集。`methodLabels` 与行数等长；`metricLabels / metricUnits` 与列数等长，均为无 missing 的真实文本标签；不含未说明的数值缺测。`metricLimits` 为指标数×2 的有限实数矩阵，每行严格递增且覆盖对应列全部展示值；同一指标跨图比较时沿用可比范围，不为每张图重新拉伸。本简例各列使用语义相容的同一顺序色图 `seriesColors`；需要不同的顺序／发散语义时应逐列显式选色或分图，不能机械共用色图。caption 写明颜色只在各指标自身尺度内解释；没有共同单位或规范化定义时不做跨列颜色大小判断。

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


片段使用 `caxis` 兼容所选 R2021a 语法基线；新版 MATLAB 将该接口名改为 `clim`，其含义都是设置颜色映射范围，不修改数值。[MATLAB colormap limits](https://www.mathworks.com/help/matlab/ref/clim.html)
