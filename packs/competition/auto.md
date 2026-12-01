# 竞赛自动选择

从用户明确名称、题面抬头、模板或附件识别 CUMCM、MCM/ICM、电工杯、认证杯。无法识别时使用通用规则。竞赛适配器只负责格式与评审侧重点，不覆盖核心建模规则。

机器入口为 `config/competition_profiles.yaml`：

1. `default_latex_template` 给出所有新建 LaTeX 工程的起点。各赛事的 `stable` 保存赛事 Pack 与语言；采用共享骨架仍须独立核验赛事身份；
2. `edition_rules` 保存页数、匿名、提交文件、AI 披露等时效性规则；
3. `verification_status` 不是 `verified` 时，不得把默认值表述为当届官方要求；
4. 当届规则必须记录 `verified_at` 和官方来源；旧年度规则到期后标记 `expired`，不得静默复用。

竞赛识别与题型分类相互独立：竞赛决定格式和交付约束，题型决定变量、模型、验证和结果表结构。
