# HSK MATLAB 科研绘图模板（当前活动模板）

本目录提供 Figure Evidence 的 MATLAB 读取与渲染接口。使用前先取得 `modules/04_figure_evidence.md` 中当前动作适用的完整原文；主求解与深化模板位于 `templates/code/matlab/`，按 User Execution Authority 使用。

每问唯一绘图入口为 `q{x}_plot.m`，问题一实例为 `q1_plot.m`，与主求解脚本、主工作簿及条件存在的 03B 脚本/工作簿同处 `问题X求解/`。

## 路径

```matlab
scriptPath = string(mfilename("fullpath"));
resultDir = string(fileparts(scriptPath));
solutionBook = fullfile(resultDir, "问题一求解结果.xlsx");
resultAnalysisBook = fullfile(resultDir, "问题一结果深化分析.xlsx");
```

先按 Module 04 的正确顺序与分析图准入核对 current 工作簿。`solutionBook` 是主结果图的必需事实源；`resultAnalysisBook` 只在 Figure Contract 实际引用已验收 03B evidence 时读取。脚本选定分析工作簿为 source 后，缺失即报错，不回退主工作簿。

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

## Scientific Figure Synthesis Gate

按 Module 04 的 Scientific Figure Synthesis Gate 与 Basic-form Challenge，从 Figure Contract 和 accepted 工作簿确定证据结构，再选择绘图实现。

## Composite Encoding Preference

按 Module 04 的 Composite Encoding Preference 判断是否组合；具体模式与数据条件见 `templates/figure/figure_enhancement_patterns.md`。

## Scientific Rendering Profile

选定视觉结构后，按 Module 04 的 Scientific Rendering Profile 确定表达元素，再查增强模板中的实现。

## Publication Rendering Grammar 快速参考

配色与排版按 Module 04 的完整 Publication Rendering Grammar 执行。以下说明 MATLAB 接口。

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

入文时按同一 Figure ID 同步实际文件、caption、邻近正文引用和框架登记。未导出时 `Export files` 留空；静态检查不自动加入 `artifacts.approved_figures`。Publication patterns 的实现见 `templates/figure/figure_enhancement_patterns.md`。

### 论文 Figure 视觉参考索引

当图型选择或布局确实需要视觉对照时，使用 `assets/figure_assets.yaml#reference_index` 先按 Evidence Structure、publication pattern 或 layout need 取得少量 asset key，再加载这些 key 对应的 `path/paths`。不得预加载整个图集，也不得把示例图的颜色、legend、面板数量或统计图型当成规则。最终视觉结构仍由 Figure Contract 与 Module 04 决定。

### Standalone project compatibility

项目正式接口保持 `core/output_contract.yaml` 的 conditional per-question layout：基础三文件；Gate=`required` 时追加 03B 两文件。Gate=`required` 的 total=5 兼容路径仍对应历史“每问五文件”接口；该术语不得解释为 Gate=`not_required` 的无条件默认。共享 style helper/profile helper 仍不是必须复制到每问目录的额外产物，不新增第六个必交文件。

使用共享实现时，`hsk_apply_scientific_style.m` 与 `hsk_publication_profile.m` 应来自同一版本，并与当前入口脚本配套；不要混用 MATLAB path 中残留的旧 helper。入口发现共享 style helper 后会直接调用它，缺少配套 profile helper、混用旧签名或共享调用出错时不会静默改走 fallback。

只把单个 `qX_plot.m` / `data_process.m` 带到独立项目目录、共享 style helper 不可见时，脚本内最小 local fallback 负责字体、字号和基础框架。它使用同一 `style` 接口，不提供或复制配色 registry，不隐式选择高对比颜色；图的数据 RGB 仍来自头部 `seriesColors`，无需新增 helper 必交文件。

## Figure Layout Gate

按 Module 04 的完整 Figure Layout Gate 决定单图、组合或拆图，再设置 `figurePosition` 和 axes 布局。

## Figure Enhancement Gate

基础布局确定后，按 Module 04 的完整 Figure Enhancement Gate 判断增强方式；实现条件与 API 见增强模板。

Figure Contract 记录 `Enhancement / Enhancement rationale`，不把 inset 坐标、透明度等实现参数写进项目语义合同。

## 图题与风格

图题、caption 与外观检查按 Module 04 执行；机理/推导图先读完整 A 类。入口默认保留可见图窗，不自动关闭、创建图表子目录或批量导出；论文阶段人工确认后，按需导出到项目级 `figures/`。

## Portfolio Gate

单图完成后，按 Module 04 的 Figure Portfolio Scientific Quality Gate、Missing Scientific Evidence Check 与入文闭环复查。Figure Contract 和正文位置同步登记到 `模型论文框架.md`；默认不生成独立 `figure_evidence` 文件。

图表交付前由助手执行 resolver 返回的内部同步检查，接口见 `scripts/README.md`；适用工作簿与来源要求服从 Figure／输出 Authority，默认不要求导出图片已经存在。

## 按需参考的绘图技巧

[绘图技巧第 12 节](../figure/figure_enhancement_patterns.md#12-按数据结构选择的绘图技巧)覆盖排序比较、真实配对、趋势区间、分布、多指标矩阵和空间/多目标/消融。配对、分段区间带和独立色限矩阵提供原创 MATLAB 片段；先绑定真实字段、键、单位和显式样式参数，再合入现有绘图段。片段没有自带数据，不能直接当作已实例化脚本，也不要求新增正式文件。

只采用有证据且有助于当前结论的技巧；静态解析不证明 MATLAB 运行或外观效果。最终图幅、字体、颜色和图例仍由用户在 MATLAB 调整。
