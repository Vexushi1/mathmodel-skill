# 出具论文审查意见

按[审查入口](../../modules/06_review_delivery.md)确定范围，初稿核对当前模型、原题要求、正文与实表。终稿再按[成品审查](../../modules/06_review/final_delivery.md#记录覆盖与交付结论)读取当届赛事要求、实际稿件、编译日志、当前 PDF 和提交包。只审阅时，在答复中给出发现，保留项目原件。

用 `templates/review/final_review_matrix.yaml` 记录检查位置、证据、范围和修法。无法查证的项目记 `unverifiable`。开放的 `blocking` 项填写对应硬性否决码，结论为 `reject_or_major_rework`。按严重程度列出发现，再按 `config/review_weights.json` 的六个维度逐项评分。题意与机制看关键困难，数学闭环看推导，数据与验证看公平对照和压力检验，结果与图表看关键差异，写作排版看定位与连贯，复现交付核实文件。每维打百分制分数，按权重加总一次，同一收益只计一次。总分、硬性否决与审查状态分列。内部返修优先处理至多三项，逐项记录修法和复评结果。

按 `core/output_contract.yaml#per_question` 核每问当前文件及求解、绘图后端。主结果验收后冻结主入口。需要深化分析时查同一数值后端的独立代码、实际工作簿和它支持的结论；无需深化时核对所记理由。项目级预处理还须查 Python 入口、已核对的结果工作簿及所选后端的图件。只做本问局部处理时，查本问实际输入和输出。

论文算法、证明和关键数值按[内容审查](../../modules/06_review/content_review.md)核对。将矩阵与核验报告作为内部审查材料，正式提交包按已核实的当届 `edition_rules.submission_files` 组装。
