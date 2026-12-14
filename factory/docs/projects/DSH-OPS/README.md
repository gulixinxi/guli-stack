# DSH-OPS：DSH 多项目协作与 GPT 审稿通道

本目录只放 DSH 运行层、待确认中心、GPT 审稿通道的规划与证据，不混入具体业务代码。

## 文档索引

- `DSH-UPGRADE-REPORT-0.5.8.md`：0.5.8 二开版升级记录、日志异常、回滚命令。
- `PLAN-DSH-OPS-01.md`：10 步建设规划（升级回归 → 多项目/审批契约 → P0 原型 → 群目标证据 → 记忆隔离 → GPT 审稿认证 → PRD 三遍分析 → 交叉复核 → 额度熔断 → 单项目试点）。
- `META-KIM-FUSION.md`：Meta-Kim 八闸门、四条铁律、执行规则、工程纪律与 DSH-OPS 的逐项映射；说明哪些已吸收、哪些这次补。
- `GPT-PRD-WORKFLOW.md`：网页版 GPT 编制 PRD、`taskctl prd` 结构校验、DSH GPT 预审位、独立复审的角色分工与使用步骤。
- `PROJECT-ISOLATION.md`：项目=群、群只做传输、三层记忆与任务进场规则。
- `STEP-02-ARCH-REVIEW.md`：Step 02 架构位只读评审结论、修正项与残余风险。
- `STEP-03-P1-CHECK.md`：Step 03 多项目 P1 原型的交互、截图、只读验收与 Owner 确认记录（已完成）。
- `STEP-03-MINIMAX-REVIEW.md`：MiniMax 首轮 REJECT、修订后代码级 PASS 的独立复审记录。
- `P1-SIMPLE-NOTES.md`：按 P0 三栏骨架重排的 P1-simple 说明、可判断性设计与实测。
- `GOAL-GATE.md`：LIBRETAIL 四阶段、acceptance、任务权重和 evidence 格式。
- `STEP-04-CHECK.md`：群 goal 写入、四阶段 UI、闸门正反例与回滚记录（已完成）。
- `STEP-05-MIGRATION.md`：Bot/群/团队三层记忆迁移、单聊边界、journal 与回滚记录（已完成）。
- `goal-gate.tasks.json`：群 goal 任务 ID、成员、权重、合同/计划/复审/lessons 映射。
- `GOAL-LIBRETAIL.json`：图书馆配群 goal 的完整快照，用于注入与回读核对。
- `evidence/STEP-04-goal-ui.png`：项目群四阶段目标面板截图。
- `contracts/approval-center.schema.json` + `contracts/samples/approval-center.sample.json`：Step 02 数据契约与样例。
- `PRD-REVIEW-PROMPT.md`：脱敏清单、审稿包模板、三遍提示词、输出 schema、交叉复核规则。

## 关键口径

- `ds-bot@0.5.8` 是二开版；源项目最新仍是 `0.3.10`。
- Meta-Kim 不丢：`taskctl`/台账做硬状态机，八闸门与铁律做纪律；不另起群主管、不做 `meta-kim-gate` 插件。
- `dsh-chatgpt-plan` 走官方 Sign in with ChatGPT；不消耗 API Key 额度，但消耗 ChatGPT 方案额度。
- 应用周限额是上限，不是独立额度池；撞限不重试、不换账号。
- GPT 只做 pre-review，不签 `review.json` 的 PASS；PRD 编制在网页版 GPT，DSH 只做结构校验与合同起草。
- 项目=群；`projectId` 是硬字段；每个任务带 `weight / gateStatus / contractRef / planRef / evidenceRefs`；没有 evidence 不允许 `pass`；`gateStatus=verified` 才要求复审。
