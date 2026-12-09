# D1/H 修改规则与验收

从 Batch C 集成提交 `9f02fdc351452e4bb65716b424fb372dd35f6873` 开工，目标为 `upgrade/v12-integration`。按 v12 定稿第四、五、七节分相邻主题交付。现有项目沿原固定提交重放，版本发布在 E 批进行。

## 本次修改规则

**Skill 正文要言简意赅、通俗易懂。** 删去免责声明、无用话语、防御性表述和同义反复。用短句说明动作。会改变方法、结论或交付的条件，写清所需证据。机器字段在负责的合同里定义一次。

## 验收

- 预处理、主求解、深化和对照实验按获批阶段核对源码、实际输入、规模、阈值、停止记录和工作簿。
- 原件按角色和实际读取的内容识别。核对改名、搬家、仅改样式重存和实际改值。已验收的生成簿按原文件字节核对。
- 候选工作簿通过验收后再晋升。复验失败、中断、重试、并发修改和搬动复现包后的结果。
- 在选定的 LaTeX 或 DOCX 稿件核对正文数字、表格、图注和所需结果图。用纯表稿、漏交必需图、错源同值和更换已验工件检验各入口。

以 Batch A 的固定样例和实际运行产物核对。记录真实工具、提交和通过的范围。按主题回退后刷新生成文件。

## 实物复验

- Excel 365 for macOS 桌面版的公开重存样例来自 simple-excel 提交 `602bb211cba53a126afbafb92839c11885e3b589`。原件为 `fixtures/golden/exceljs/canonical.xlsx`，另存件为 `fixtures/golden/excel-365/canonical.from-exceljs.xlsx`。文件 SHA-256 分别以 `8622103615a2` 和 `54129f4bd011` 开头。读取 Data 表第 2–5 行，以 Id 为键，核对 Id、Name、LeadingZeros、Float、Percent、Currency、Bool 七列，两次表值摘要一致。把 EscapeLiteral 列纳入读取后，旧文本 `_x0041_` 已变成 `A`，原结果失效。[桌面 Excel 的生成记录](https://github.com/jetstreamapp/simple-excel/blob/602bb211cba53a126afbafb92839c11885e3b589/fixtures/golden/excel-365/STEPS.md)
- 本地用 LibreOffice Calc 的 XLSX 过滤器重存两个样本的流量表。文件字节改变，按编号和流量计算的表值摘要一致。
- Python 实际运行样本把 1250 g 换算为 1.25 kg。试验从候选入口完成只读检查、正式登记和重复提交。质量门改为失败后，已验工作簿和 State 保持原字节。替换正式簿会被查出。按包内相对路径在另一目录运行，同一条记录仍为 1.25 kg。
- 中断在工作簿替换之后时，输入未变可补齐 State。输入已变则恢复原工作簿及原 State。遇到第三方改写的目标，保留该文件及恢复记录。
