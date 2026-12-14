# DSH 多项目协作 + GPT PRD 审稿通道 — 建设规划 v0.1

plan-format: 1

## Objective

在已升级 `ds-bot` 二开版 0.5.8 的 DSH 上，把“单项目、只收问题”的 P0 待确认中心，推进为“多项目、问题 + 审批 + 阶段证据可追踪”的协作层；同时把 ChatGPT 订阅（`openai-codex`）做成受控的 PRD 预审位，只做候选发现，不抓网页、不碰客户数据、不替代验收。**老金 Meta-Kim 的八闸门、四条铁律、执行规则和工程纪律继续作为治理底座，不因版本升级丢失。**

## 现状事实（规划前已核对）

- `ds-bot@0.5.8` 已安装进 `C:\Users\Administrator\.dsh\profiles\desktop`，`pnpm list` 与 `node_modules/ds-bot/package.json` 均为 `0.5.8`。
- 0.5.8 是**二开版**，源项目最新仍是 `0.3.10`；本机用本地 tarball `D:\guli\packages\ds-bot-0.5.8.tgz` 安装。
- 升级前 `~/.dsh` 已全量备份到 `D:\guli\backups\dsh-before-dsbot-0.5.8-20261126-205715`，约 419.7 MB。
- 升级后 DSH 进程正常，主窗口标题 `谷粒·产品 — DeepSeek Harness`；`state.json` 有 1 个主脑 + 8 个公共岗位；升级时 2 条 open questions，UI 回归后产品问题已用消息回答，剩供应链 1 条。
- 启动日志有两类警告：旧 session 索引 `session not found`（低风险）；模型选择 `cannot get property "agents" without inject`（启动期出现，Step 01 UI 回归未阻断）。
- `dsh-chatgpt-plan@0.1.4` 已安装但兼容范围不含 DSH `0.2.2-rc.5`；已切换 `dsh-codex-subscription@3.2.31` 并激活，启动日志确认 `loaded 3.2.31`。旧插件依赖与 tarball 保留用于回滚。
- ChatGPT 订阅 OAuth 已于 2026-11-27 完成：设置页 `认证有效`，诊断日志 `login/start completed`，模型目录 851,092 bytes / 12 个模型。旧 `codex-plan/connection` 结构只作历史记录，不作为登录证据。
- P0 原型 `DSH待确认中心-P0原型.html` 仍是单项目、只收 `questions`、不能提交。

## Constraints

- 子 Agent 开始前先读本文件、`DSH-UPGRADE-REPORT-0.5.8.md`、`YUYU-DS-BOT-0.5.8-READING.md`。
- 不直接改 `node_modules/ds-bot` 里的 vendor 代码；确需修改时先 fork 到 `D:\guli\packages\ds-bot-0.5.8-fix`，重新打包并固定版本。
- 不抓 `chatgpt.com` 网页接口、不做 DOM 自动提交、不把浏览器 Cookie 当 API。用 `dsh-codex-subscription` 的 ChatGPT 浏览器登录流程。
- ChatGPT 方案额度是方案级共享用量，不是无限免费；应用周限额只是“上限”，不是独立额度池。不得自动重试额度错误。
- `dsh-codex-subscription@3.2.31` 是社区插件，不是 DeepSeek 官方插件；它兼容 rc.5，但必须按 Step 06 做登录、空跑与回归，不能假定“装上就能用”。
- 客户数据、手机号、价格、合同、密钥、未公开代码不得进入 GPT 审稿包；审稿包必须先脱敏并留发送清单。
- 一个项目一个群；公共岗位只做模板；Bot 级记忆只放通用方法，不写项目事实。
- 不拆 50 个 host 模块；不把群聊当项目管理系统；私有 Bot 不是硬安全边界。
- 每个阶段 `pass` 必须带 evidence；没有证据不允许 `complete`。
- P0 原型在 Step 03 通过前保持只读，不提交答案、不写 state。

## Prerequisites

- [ ] Owner 确认：0.5.8 继续用，且接受“二开版”与“源项目 0.3.10”两个口径并存。
- [x] Step 01 的 UI 回归通过；模型选择页、Bot 详情页、群成员页、发消息、切模型五项均已实测。
- [x] 选定 1 个试点项目和 1 份可脱敏的 PRD/需求草案：`LIBRETAIL` / `PRD-LIBRETAIL-PILOT-01.md`（内部真实项目，不含客户现场数据；D1–D4 仍待 Owner）。
- [~] ChatGPT 登录已完成；Codex 订阅页可见 5 小时/周额度，但未发现按应用设 10% 的原生入口，改用手工 10% 周预算 + 账本闸门。
- [ ] 确认数据分级：哪些字段可发给外部模型，哪些必须本地脱敏。
- [ ] 升级前备份仍可访问；回滚命令已演练过一次（不真正回滚数据）。

## Design Decisions

1. **0.5.8 固定版本，不自动升级。** 二开版没有源项目版本语义，升级必须人工确认、打包、备份、回归；禁止后台自动更新。
2. **项目=群，`projectId` 是硬字段。** 问题、审批、决策、任务、记忆、证据都必须带 `projectId`；没有 `projectId` 的条目不进聚合中心。
3. **待确认中心统一收三类。** `question`、`approval`、`decision` 同一套卡片协议；审批卡必须能回到原 Bot/群回答，不能只显示问题。
4. **阶段证据闸门沿用 0.5.8。** 群目标按 `drafting → active → paused → complete/stopped`；每个 stage 有 `acceptance`；`pass` 必须交 `evidence`；全部 stage pass 才能 complete。
5. **三层记忆。** `memory/bots/<botId>` 放方法；`memory/groups/<groupId>` 放项目事实；`memory/team` 放全局规则。公共岗位直接单聊不承载跨项目事实。
6. **GPT 审稿走 ChatGPT 订阅通道，不走网页抓取。** 用 `dsh-codex-subscription@3.2.31` 的 `openai-codex` provider；它不消耗 API Key 额度，但消耗 ChatGPT 方案额度。网页版只做人工第二意见，不作为自动 worker。
7. **GPT 输出是“候选发现”，不是验收证据。** 每条发现必须带原文依据、严重度、待确认问题、建议验收；由 DeepSeek/MiniMax 交叉复核、Owner 裁决后才进 `Review Log`。
8. **审稿包先脱敏，再出境。** 只发结构化需求、约束、角色、状态机、验收草案；不发客户名单、价格、合同、密钥、完整源码。
9. **额度熔断。** 每次请求前检查剩余额度；首期周预算 10%，周额度降至 90% 即停；无平台原生 10% 入口时按 `gpt-usage.jsonl` 手工执行；收到 429/额度错误立即停；不自动重试、不换账号、不绕限额。
10. **GPT 审稿位无工具。** 该 Bot 只做文本审稿，capabilities 为空，不给 shell、文件写、浏览器、数据库权限；结果人工落盘。
11. **先单项目试点，再扩多项目。** Step 06–10 只在一个项目跑；没有量化和人工复核，不推广到全部群。
12. **P0 先只读，后接提交。** 提交答案、写 state、广播决策必须等数据契约和回滚验证通过，避免原型直接改生产状态。
13. **Meta-Kim 是治理底座，不是第二套系统。** 八闸门、四条铁律继续保留：硬状态机在 `taskctl`/台账，纪律在合同与检查项；群只做传输，不设改状态的群主管。详细映射见 `META-KIM-FUSION.md`。
14. **GPT 是预审位，不是 Meta-Review 签字人。** GPT 可做 PRD 审讯、边界扫描、Step 02 契约的候选问题发现；不得签 `review.json` 的 PASS，不得替代独立复审和 Owner。写审必须换模型，写审同模型直接不通过。
15. **轻/标准/重三档写成 `weight` 字段。** `light` 只记完成；`standard` 必须复审；`heavy` 走完整八闸门。轻活临时升级要留事件，不能靠 Owner 每次记忆。
16. **并行与依赖必须声明。** 任务要有 `dependsOn`、`parallelGroup`；无依赖声明默认串行；循环依赖判规划无效。写审冲突按“证据优先 → 第三方交叉 → Owner 裁决”。

## Meta-Kim 治理底座（跨步骤约束）

老金那套 Meta-Kim 不能丢，也不能照 0.5.1 做插件。固定口径：

| Meta-Kim | DSH-OPS 落点 | 硬/软 |
|---|---|---|
| Critical 目标合同 | `docs/projects/<id>/CONTRACT.md` + `contractRef` | 硬 |
| Fetch 能力盘点 | `capabilityRef` + 执行器实测清单 | 半硬 |
| Thinking 方案与交付契约 | `planRef` + `--check` / `--criteria` | 硬 |
| Execution 执行 | `run` / `dispatch` | 硬 |
| Review 初审 | `complete` 退出码 + 产物哈希 | 硬 |
| Meta-Review 元复审 | `taskctl review` 另一模型签 PASS/REJECT | 硬 |
| Verification 证据核验 | `verify` + `evidenceRefs`（路径/sha256/命令输出） | 硬 |
| Evolution 沉淀 | `lessons/<project>.md` 至少 3 条 | 半硬 |
| Dealing 中途变更 | `cancel` 旧单 + 新 `task_id` + 重签合同 | 硬 |

四条铁律：追问强于猜测、搜索强于假设、计划强于冲动、验证强于信任。对应入口动作是：缺合同不建单、先查重、标准/重单先有 `planRef`、无证据不算 pass。

## Invariants

每个 Step 完成后必须保持：

- 所有 open 的 `question / approval / decision` 都有 `projectId`、`sourceBotId`、`groupId`、`status`、`createdAt`；不得出现孤儿卡。
- 同一 `projectId + decisionKey` 只保留一个 active 决策；重复项标 `supersededBy`，不静默覆盖。
- 任何 stage `pass` 都能追到 evidence：文件路径、sha256、命令输出或对账结果；无 evidence 的 pass 一律拒绝。
- GPT 审稿包不含密钥、手机号、客户真名、合同价、未公开源码；发送清单可审计。
- GPT 审稿位不能调用 shell、文件写、浏览器、数据库；只能接收文本、返回文本。
- 周预算达到 10%（周额度降至 90%）或出现 429/`LOCAL_AGENT_QUOTA` 后停止请求；不得自动重试。
- `state.json` 单写者；两个 DSH 实例不同时写同一 profile。
- 不因升级/清理删除用户现有 Bot、群、问题；清理旧索引前先导出清单。
- 回滚只回滚代码/配置；恢复 `~/.dsh` 数据前必须先另存当前数据。

## Agent Autonomy Boundary

**Autonomous**：
- 读文档、读 state、生成 schema/原型/提示词、跑只读校验、写报告、做本地测试。
- 在非生产 profile 或 staging 中做验证。

**User-confirmed**：
- 改 `package.json`、升级/降级插件、重启 DSH、改 model provider、创建新 Bot。
- 向 ChatGPT 发送任何项目内容；设置应用周限额。
- 写 `state.json`、提交答案、广播决策、删除旧 session/索引。
- 恢复 `~/.dsh` 备份、执行数据库 migration。

**Forbidden**：
- 自动抓取 `chatgpt.com` 页面、自动提交、自动绕过验证码/限额。
- 把客户数据/密钥/未公开源码发到外部模型。
- 用 GPT 输出直接签 `PASS` 或 `OWNER_APPROVED`。

## Prescription Calibration

- **Zero freedom**：版本号、备份路径、回滚命令、`projectId` 字段、审批卡字段、发送清单、额度熔断阈值、禁止抓网页。
- **Low freedom**：schema 结构、原型交互、阶段划分、审稿提示词结构；按意图实现，可调整细节。
- **High freedom**：前端样式、文案、日志格式、脚本实现方式。

## Steps

### Step 01: 0.5.8 升级回归与版本冻结 [x]

**Size**: M
**Agent**: strongest

**Context**：安装成功不等于功能可用。当前有模型选择注入警告；必须先证明设置页、Bot 详情、群成员、发消息、切模型都正常，否则后续所有多项目设计都建立在坏地基上。版本口径已纠正：0.5.8 是二开版，源项目 0.3.10。

**Tasks**：
1. [exact] 记录版本证据：
   ```powershell
   Set-Location 'C:\Users\Administrator\.dsh\profiles\desktop'
   pnpm list ds-bot --depth 0
   (Get-Content '.\node_modules\ds-bot\package.json' -Raw | ConvertFrom-Json) |
     Select-Object name,version
   ```
2. 打开 DSH：设置 → 模型；逐个检查 8 个 Bot 的模型下拉、当前模型、reasoning effort。
3. 打开“谷粒·产品”“谷粒·供应链”详情页，确认模型不是空白、不是“未应用”。
4. 在图书馆项目群发一条无风险测试消息（例如“在的，做个模型连通测试”），观察是否走对应 provider、是否报 `cannot get property "agents" without inject`。
5. 切换一个 Bot 的模型，再切回；记录是否即时生效、是否影响其他 Bot。
6. 清理/重建旧 session 索引前先导出清单；只处理 `session not found`，不删现有 Bot。
7. 写 `UPGRADE-REPORT-0.5.8.md` 的“回归结果”小节；附截图路径。

**Rollback**：按 `DSH-UPGRADE-REPORT-0.5.8.md` 的回滚命令恢复 `package.json.bak` 并重装 0.3.10；不要先恢复 `~/.dsh` 全量备份。

**Verification**：
- [x] `pnpm list` 显示 `ds-bot@0.5.8`。
- [x] 设置页有模型列表，不是空白。
- [x] 至少 2 个 Bot 能发消息并收到回复：谷粒·产品（MiniMax）、谷粒·验收（DeepSeek Account）。
- [x] 切换模型后，Bot 详情页与群成员页显示一致。
- [x] 无新增 `cannot get property "agents" without inject`；启动期 5 条已记录，未阻断模型下拉。

**Exit criteria**：0.5.8 的模型选择、Bot、群、发消息四项通过；否则回滚，不进入 Step 02。

**执行记录（2026-11-26 21:20–21:35）**：五项 UI 检查通过，详见 `DSH-UPGRADE-REPORT-0.5.8.md` 第七节。可进入 Step 02；不需要回滚。

---

### Step 02: 多项目/审批数据契约 [x]

**Size**: M
**Agent**: strongest

**Context**：P0 只收 `questions`，且没有 `projectId`。0.5.8 的隐藏群 Session 会吞掉 DSH 原生审批卡，所以待确认中心必须同时收 `question` 和 `approval`，否则用户仍然“卡在某个 Bot 里看不见”。这一步还要把 Meta-Kim 的合同、能力、规划、复审、证据、沉淀字段一起收进契约，否则老金那套只留在旧手册，新层又丢。

**Tasks**：
1. 在 `docs/projects/DSH-OPS/contracts/` 写 `approval-center.schema.json`，定义：
   - `Project`：`id, name, status, owner, groupId, contractRef, weightPolicy, createdAt`
   - `PendingItem`：`id, projectId, taskId, kind(question|approval|decision), weight(light|standard|heavy), sourceBotId, groupId, title, detail, options, defaultOption, blockingSince, status(open|answered|superseded|closed), gateStatus(not_started|running|waiting_review|verified|stopped), answerEndpoint, contractRef, planRef, dedupeRef, capabilityRef, dependsOn[], parallelGroup, reviewRef, preReviewRef, evidenceRefs[], supersededBy`
   - `Decision`：`projectId, decisionKey, value, decidedBy, decidedAt, evidenceRefs[], source`
   - `Evidence`：`id, type(file|command|sql|review|url), ref, sha256?, capturedAt, reviewVerdict?, reviewerModel?, executorModel?`
   - `GatePolicy`：`weight, contractRequired, capabilityRequired, planRequired, reviewRequired, lessonsRequired, requiredGates[]`
2. 写 2 个项目、1 条 question、1 条 approval、1 条 decision 的样例 JSON；另写 `light / standard / heavy` 三档 GatePolicy 样例，审批样例必须带 `taskId`、`contractRef`、`weight`。
3. 写最小校验脚本 `scripts/validate-approval-center.mjs`，用 Node 内置 `assert` 或已安装的 JSON Schema 校验器；不新增重依赖。至少校验：`projectId/taskId/weight/gateStatus` 必填、`standard/heavy` 必须有 `contractRef` 与 `planRef`、`dependsOn` 无环、`evidenceRefs` 必须存在、`gateStatus=verified` 的 `reviewRef` 不能为空。
4. 在 `docs/projects/DSH-OPS/PROJECT-ISOLATION.md` 写死：项目=群；群只做传输，状态/审批/证据只在台账；公共岗位=模板；Bot memory 只放方法；项目事实只进 group memory；不设改状态的群主管。
5. 定义 `decisionKey` 规则：`<projectId>:<topic>:<scope>`；同 key 的重复问题只能 `superseded`，不能并存。
6. 在 `docs/projects/DSH-OPS/META-KIM-FUSION.md` 标出本步承接的字段；schema 字段变更必须同步该文档，避免两套口径。

**Rollback**：删除新增 schema/样例/脚本；不改 state。

**Verification**：
- [x] `node scripts/validate-approval-center.mjs` 通过。
- [x] 样例中每个 item 都有 `projectId`、`taskId`、`sourceBotId`、`groupId`、`weight`、`status`。
- [x] `standard/heavy` 缺 `contractRef`、`planRef` 时校验失败；`gateStatus=verified` 缺 `reviewRef` 时也失败；`light` 可跳过复审。
- [x] `evidenceRefs` 指向不存在的证据时校验失败；`dependsOn` 成环时校验失败；`parallelGroup` 能聚合。
- [x] 同一 `projectId + decisionKey` 的重复 active 项被拦住；重复项仍按 `supersededBy` 收敛。
- [x] `PROJECT-ISOLATION.md` 明确“群只做传输，不设改状态的群主管”。

**Exit criteria**：schema、样例、校验脚本、隔离文档、Meta-Kim 字段对照五件齐全；架构位只读评审通过。

**执行记录（2026-11-26 21:50–22:20）**：`contracts/approval-center.schema.json`、`contracts/samples/approval-center.sample.json`、`contracts/samples/PLAN-DEMO-001.md`、`contracts/samples/PLAN-GATE-002.md`、`scripts/validate-approval-center.mjs`、`PROJECT-ISOLATION.md` 已落盘；样例校验通过（2 项目 / 2 待确认 / 1 决策 / 3 证据 / 3 策略，并行组 `demo-frontend:1`）；`--strict-files` 通过；已实测 6 个正反例。架构位只读评审 PASS，报告见 `STEP-02-ARCH-REVIEW.md`；残余风险不阻塞 Step 03。

---

### Step 03: P0 原型升级为多项目待确认中心 [x]

**Size**: M
**Agent**: default

**Context**：现有 `DSH待确认中心-P0原型.html` 是单文件、单项目、只读、只收问题。本步只升级展示与筛选，不接提交、不写 state。

**Tasks**：
1. 在原型内嵌一份脱敏快照，包含 2 个项目、2 条 question、1 条 approval、1 条 evidence；不依赖 `fetch` 本地 JSON。
2. 增加项目切换器；切换后“待我处理”“群行聚合”“审批卡”随之过滤。
3. 增加类型标签：`问题`、`审批`、`决策`；审批卡显示 `blockingSince`、`options`、`default`、`answerEndpoint`。
4. 增加 evidence 区：显示文件路径、sha256 前 12 位、时间；没有 evidence 的 stage 标红。
5. 保持只读：不提供提交按钮；最多提供“复制问题摘要”，不写剪贴板以外的状态。
6. 保留原有视觉语言；不引入外部 CSS/JS；单文件可直接打开。

**Rollback**：覆盖前先备份旧 HTML；新文件另存 `DSH待确认中心-P1原型.html`，不覆盖 P0。

**Verification**：
- [x] 打开新 HTML，切换项目后列表变化正确。
- [x] 审批卡能显示来源 Bot/群、阻塞时长、选项、默认项。
- [x] 没有 evidence 的阶段有醒目标记。
- [x] 页面无提交按钮、无网络请求。
- [x] 1600×1000 与 390×844 各截一张图。
- [x] Owner 目视确认（2026-11-26 22:56，确认 Guli Bot 改名版与三张截图无问题）。

**Exit criteria**：多项目筛选、问题+审批聚合、证据展示三项可用；Owner 目视确认。

**执行记录（2026-11-26 22:12）**：P1 另存为 `DSH待确认中心-P1原型.html`，P0 未覆盖。内嵌 2 项目、3 待处理（2 问 1 审批）、1 决策、6 证据；Playwright 实测项目切换 3→2、审批筛选 1 张、默认项“暂缓”、回跳 `dsh://group/session-gate-demo-001`、决策台账 1 条；外部请求 0、表单/提交按钮 0。截图 `P1-preview-1600.png`、`P1-preview-mobile.png` 已生成。验收明细见 `STEP-03-P1-CHECK.md`。

**复审记录（2026-11-26 22:35–22:40）**：`MiniMax-M3.1-Flash` 首轮全文复审 `REJECT`，指出项目过滤、Fetch 红标、GATE 时序三项代码级阻断；修订后由 `MiniMax-M2.5` 复跑相关 JS 与验收记录，结论 `PASS`，阻断项 0。复审记录见 `STEP-03-MINIMAX-REVIEW.md`，结构化结论见 `STEP-03-MINIMAX-REVIEW.json`。

**完成记录（2026-11-26 22:56）**：按 Owner 反馈把左上角 `DS Bot` 改为 `Guli Bot`，三张截图重新生成；Owner 目视确认无问题。Step 03 完成，可进入 Step 04。

---

### Step 04: 群目标阶段与证据闸门 [x]

**Size**: M
**Agent**: strongest

**Context**：0.5.8 已有 `group_goal` 状态机和 `pass` 证据要求，但现有项目群没有把 12 步蓝图映射成阶段。没有映射，`complete` 仍然靠聊天口头说。Meta-Kim 的八闸门要在 task 级跑，stage 只聚合 task 证据，不能拿一句“阶段完成”代替。

**Tasks**：
1. 在 `docs/projects/DSH-OPS/GOAL-GATE.md` 定义 4 个阶段：
   - `G0 事实与基线`：Git/备份/决策单/试点，且 `CONTRACT.md` 已签
   - `G1 数据与库存底座`：schema、migration、双写、对账
   - `G2 馆配主链路`：采购、批次、到货、履约、应收
   - `G3 零售与结算`：价格、订单、退换、结算、切读
2. 每个阶段写 `acceptance`（3–5 条）和 evidence 类型；`pass` 必须提交路径/sha256/命令输出，并聚合 task 级证据。
3. 每个 task 按 `weight` 走八闸门：`light` 至少 Critical/Execution/Verification；`standard` 加 Review/Meta-Review；`heavy` 全走，且合同先行。
4. 在项目群创建 group goal，把阶段挂到 room；不新写一套项目管理器；群主管不改状态。
5. 写 `scripts/check-goal-evidence.mjs`（只读）：按 0.5.8 实际 goal 字段扫描 `state.json`，发现 `pass` 无 evidence 时退出码 1；`standard/heavy` 缺 `review.json`、`lessons` 缺 3 条实质内容时也退出码 1。
6. 在 `BLUEPRINT-01.md` 的 Step 11 引用本闸门；不复制两套标准。

**Rollback**：删除脚本/文档；已创建的 group goal 标 `paused`，不删除历史。

**Verification**：
- [x] 4 个阶段都有 acceptance 和 evidence 类型。
- [x] 手动构造一个“无 evidence 的 pass”，脚本退出码为 1。
- [x] 标准单缺 `review.json` 时脚本退出码为 1；补齐 PASS 后为 0。
- [x] Evolution 没有 3 条实质沉淀时脚本退出码为 1。
- [x] 有 evidence 的 pass 退出码为 0。
- [x] 项目群 UI 能看到阶段与当前状态。

**Exit criteria**：无 evidence 不能 pass；标准/重单缺复审不能 pass；项目群 goal 可被 Owner 看到并理解。

**执行记录（2026-11-26 23:39–23:52）**：

1. `GOAL-GATE.md` 定义 G0–G3、每阶段 5 条 acceptance、evidence 文本格式、三档权重与八闸门；`goal-gate.tasks.json` 定义 14 个任务，heavy 7、standard 6、light 1。
2. `GOAL-LIBRETAIL.json` 生成完整 goal 快照：4 stage、14 task、`current=0`、G0 `active`，room 为「图书馆配·项目组」。
3. 关闭 DSH 并结束 5 个驻留进程后，备份 `state.json` 为 `state.json.bak-20261126-153928-before-step04-goal`（62,461 bytes，SHA256 `8fcf33a9…b3f88`）；一次性脚本把 goal 注入 room `session-668cef35-cde8-4d65-b64f-641ed8f3090b`，回读 `goal.id=goal-libretail-20261126`；重启 DSH 后 goal 仍在。
4. 项目群 UI 显示「图书馆配 MVP 四阶段推进」、`1/4`、G0 当前阶段；展开后有 `1 2 3 4` 四个页签，G0 的 5 条完成标准与 t1–t3 责任人可见。截图 `docs/projects/DSH-OPS/evidence/STEP-04-goal-ui.png`。
5. 真实 state 运行 `node scripts/check-goal-evidence.mjs --state ... --goal "图书馆配·项目组" --strict`：4 stage / 0 passed / current 0，退出码 0，阻断 0。
6. 夹具实测：完整 PASS 退出 0；无 evidence pass 退出 1；标准单缺 review 退出 1；lessons 2/3 退出 1。明细见 `STEP-04-CHECK.md`。
7. `BLUEPRINT-01.md` Step 11 第 5 条已改为引用 `GOAL-GATE.md` 与检查脚本，不复制第二套标准。

**完成记录（2026-11-26 23:52）**：6 项 Verification 全部满足；Step 04 完成。真实 goal 已 active，G0 尚未 pass，后续按 G0 任务推进。直接注入 state 是一次性受控操作，不作为常规写通道；回滚步骤见 `STEP-04-CHECK.md` 第六节。

---

### Step 05: 记忆分层与项目隔离 [x]

**Size**: M
**Agent**: default

**Context**：0.5.8 有三层记忆，但当前 Bot 级记忆可能混入项目事实。多项目并行时，公共岗位直接单聊会串项目。

**Tasks**：
1. 按 `PROJECT-ISOLATION.md` 给每个项目建 group memory；把现有图书馆项目的价格、库存、客户决策从 Bot 记忆迁到 group 记忆。
2. Bot 记忆只保留方法：如何写采购单、如何验库存、如何做 MARC 校验。
3. 给公共岗位加一条规则：接活必须带 `projectId`；没有 `projectId` 的任务拒绝执行或回问。
4. 直接单聊只做方法咨询；项目事实一律进项目群。
5. 写一次迁移清单：迁移了哪些条目、留在 Bot 记忆的哪些条目、为什么。

**Rollback**：记忆写入有 journal；按 journal 撤销；不删除原文件。

**Verification**：
- [x] 任意 Bot 单聊读不到别的项目 group memory。
- [x] 项目群内能读到本项目事实。
- [x] Bot memory 中没有客户名/价格/合同号。
- [x] 迁移清单可追溯。

**Exit criteria**：三层记忆职责清晰；项目事实不再散落在 Bot 单聊。

**执行记录（2026-11-26 23:56–00:05）**：

1. 迁移前只有大鱼有 Bot 私有 `MEMORY.md`（4 条，963 bytes）；无其他 Bot 私有记忆。原文件归档为 `memory/archive/step05-bot-memory-session-ef28b2c7-20261126.md`，SHA256 `e28dfb35…a2b92`。
2. `09a7` 谷粒官网团队关系移入 `谷粒官网` 群记忆；`4b74` 图书馆配团队/阶段说明移入 `图书馆配·项目组` 群记忆，并新增 `9f3a` 群 goal 四阶段索引；`51a5` 模型分审、`0e8d` 停止开发规则移入 `team/shared.md`；新增 `7c1d` 公共岗位进场规则。
3. 大鱼 Bot 私有 `MEMORY.md` 清空项目事实，只剩空 Index；未给其余 8 个 Bot 新建空记忆。两个含旧项目词的记忆快照移出 `snapshots/`，归档到 `memory/archive/step05-stale-snapshots/`。
4. 9 个 Bot 的 `instructions` 全部追加“接活必须带 `projectId`；没有则拒绝/回问；单聊只做方法咨询，不搬运 group memory；项目事实只写群记忆，绝不写 Bot 私有记忆”；8 个角色说明文件同步。
5. Journal 追加 11 条（10 条 add/remove + 1 条 replace）；新增 `scripts/check-memory-isolation.mjs`，检查 Bot 记忆、快照、群记忆、team 规则、9 个 Bot 指令和 `memory.js` 的 roomId/成员守卫。
6. 实测 `node scripts/check-memory-isolation.mjs` 退出 0：bots 9 / rooms 2 / projectTerms 8；Bot 私有记忆与快照无项目词，群记忆有项目事实，team 有 projectId 规则。
7. 迁移前备份 `state.json`（79,007 bytes，SHA256 `961c77a3…31d3`）与完整 `memory` 目录（54 files）；DSH 重启后 goal 仍 active。明细见 `STEP-05-MIGRATION.md`。

**完成记录（2026-11-27 00:05）**：4 项 Verification 全部满足；Step 05 完成。单聊边界先用源码注入路径 + 数据扫描验证；客户名/价格/合同号等业务事实等进场后只写本项目群记忆。

**补充实测（2026-11-27 00:31–00:33）**：按用户要求补做一条真实单聊 DM，实际发到 `谷粒·供应链`（`session-104ee0f8-e8c4-467d-892e-1173f6e5a8db`）。模型真实回复「看不到」项目群目标，只能读到 `team/shared.md` 四条团队规则；会话缓存显示 `llmMs=8192`、`ttftMs=2960`、`outputTokens=818`、模型 `minimax-api / MiniMax-M3.1-Flash`，证明真实模型调用。截图 `evidence/STEP-05-dm-supply-modelcall.png`，SHA256 `5719A43C…B410562`。明细见 `STEP-05-DM-CHECK.md`。

---

### Step 06: GPT 审稿通道认证与熔断 [x]

**Size**: M
**Agent**: strongest

**Context**：原计划使用 `dsh-chatgpt-plan@0.1.4`；该插件与 DSH `0.2.2-rc.5` 不兼容，已改为 `dsh-codex-subscription@3.2.31`（provider `openai-codex`）。ChatGPT 方案额度仍是同一账户上限，应用周限额只是上限，不是独立池。不得抓网页、不得自动重试额度错误。**PRD 编制在网页版 GPT 完成，`谷粒·GPT审稿` 只做预审，不抢作者、不签 PASS。**

**启动预检（2026-11-27 00:37）**：旧插件 `dsh-chatgpt-plan@0.1.4` 的 `engines.dsh` 只到 `0.2.2-rc.1`，不覆盖当前 `0.2.2-rc.5`；设置 → 模型只有 `DeepSeek deepseek-official`、`DeepSeek Account deepseek-account`、`MiniMax minimax-api`。截图 `evidence/STEP-06-models-no-chatgpt.png`，SHA256 `8EC527CE…F42B1`。明细见 `STEP-06-PREFLIGHT.md`。

**插件切换（2026-11-27 00:52）**：Owner 改选「换兼容插件」。已安装 `dsh-codex-subscription@3.2.31`，`engines.dsh` 覆盖 `>=0.2.2-rc.1 <0.2.3-0`；profile 依赖与 bundles 已激活，旧 `dsh-chatgpt-plan` 已从 active bundles 移除但保留依赖用于回滚。启动诊断 `~/.dsh/state/codex-subscription/diagnostic-log.jsonl` 记录 `loaded 3.2.31`（DSH 0.2.2-rc.5, node v24.21.0, win32）。预检门 `scripts/check-step06-preflight.mjs` 返回 `READY_FOR_AUTH`、`EXIT=0`。切换前备份在 `backups/profile-before-step06-switch-20261127-0045/`。

**认证与验收（2026-11-27 03:40）**：Owner 已完成 ChatGPT 登录，设置页显示 `认证有效`，诊断日志 `login/start completed`，模型目录 851,092 bytes / 12 个模型。`谷粒·GPT审稿` 用 UI 新建（`session-899ec67e-995a-4ac5-a7d9-e234f76416d2`），模型 `openai-codex/gpt-6.2-sol`，`high`，再用 `/permission read-only` 将会话切到 `read-only`。空跑回复 `OK`；合成演练包 `REH-2026-11-27-001` 产出 3 条 finding；`gpt-pre-review.json` 过 schema；`gpt-usage.jsonl` 写入 3 条真实记录。周额度快照：5 小时 99%、每周 100%（12/3 16:32 重置）；平台无按应用设 10% 的原生入口，10% 改为手工预算 + 账本闸门。明细见 `STEP-06-CHECK.md`。

**已知边界**：手工注入 `state.json` 的 Bot 缺少真实会话，发送报 `session not found`；必须走 UI 新建。`bot.permission` 不自动改写已有会话，只读靠 `/permission read-only`。当前只审合成演练包，真实 Step 02 试点尚未选定。

**Tasks**：
1. 在 DSH 设置 → Codex 订阅 → 开始，查看连接状态；未连接时由 Owner 手动点“浏览器登录”，完成官方 OAuth；不允许自动填账号密码。
2. 在 Codex 订阅页记录 5 小时/周额度；实测平台没有按应用设 10% 的原生入口，首期 10% 以手工周预算 + `gpt-usage.jsonl` 执行，并保留额度截图。
3. 创建一个 `谷粒·GPT审稿` Bot：
   - provider：`openai-codex`；模型从账号目录选择，不硬编码；
   - capabilities 为空；permission 只读；workDir 不指向客户目录；
   - instructions 只做 PRD/契约预审，输出候选发现；不写代码、不改文件、不查数据库、不签 PASS/REJECT。
4. 写 `docs/projects/DSH-OPS/GPT-REVIEW-GUARD.md`：
   - 发送前检查额度；周预算 10%（周额度降至 90%）即停；
   - 429/`LOCAL_AGENT_QUOTA` 停，不重试；
   - 每次请求记录时间、Bot、模型、输入字符数、输出字符数、结果码；不记录正文；
   - 失败回退 MiniMax/DeepSeek，不换账号绕限额。
5. 做一次**空跑**：只发“请回复 OK，不要分析”的最小请求，确认链路与额度记录；不发项目内容。
6. 空跑通过后，用一份**合成脱敏演练包**先验证预审结构；Step 02 试点选定后再用其 schema 摘要做真实第一份预审包。GPT 只回 `finding_id`、`severity`、`evidence`、`question`、`acceptance`，结果落 `gpt-pre-review.json`，不写入 `review.json`。

**Rollback**：禁用/删除 `谷粒·GPT审稿`；从 active bundles 移除 `dsh-codex-subscription`，恢复 `backups/profile-before-step06-switch-20261127-0045/` 的 profile 文件；旧 `dsh-chatgpt-plan@0.1.4` 依赖与 tarball 保留，但不重新启用（仍不兼容 rc.5）。

**Verification**：
- [x] 设置页显示 Codex 订阅已连接（`认证有效`）。
- [x] 能看到模型列表，至少一个可用模型（12 个，含 GPT-6.2-Sol、GPT-6.1-Terra）。
- [x] 空跑返回 OK，日志有 usage 记录（`gpt-usage.jsonl` 3 条）。
- [~] 人为触发额度错误的熔断未实触发：为避免消耗额度，本轮只做规则级验收（429/`LOCAL_AGENT_QUOTA` 一律停、不重试），未伪造额度错误截图。
- [x] `谷粒·GPT审稿` capabilities 为空，会话 `permissions.preset=read-only`。
- [x] 预审结果只落 `gpt-pre-review.json`，没有 `review.json` 的 PASS/REJECT。

**Exit criteria**：官方 OAuth 可用、审稿 Bot 无工具、10% 周预算人工闸门可执行；Step 06 记为 `[x]`，但保留“额度错误未实触发”的规则级验收说明。不进入真实 Step 02 试点预审，直到 Owner 选定项目。

---

### Step 07: PRD 审稿包与三遍分析 [x]

**Size**: M
**Agent**: default

**Context**：PRD 由网页版 GPT 先编制成 8 节 Markdown，DSH 不抢作者；本步只解决“怎么审”。直接粘一整篇 PRD 给模型，通常得到泛泛建议。需要固定“包 + 三遍 + 结构化输出”，才能把 GPT 变成可用的审稿位。每遍都要按 Meta-Kim 的入口问：目标合同是否清楚、能力是否有缺口、依赖是否成环、验收是否可核验。

**Tasks**：
1. 写 `docs/projects/DSH-OPS/PRD-REVIEW-PROMPT.md`，包含：
   - 发送前脱敏清单；
   - 审稿包模板（目标、用户、范围、非目标、约束、状态机、数据、权限、失败/回滚、验收草案）；
   - 三遍提示词：需求审讯、边界/异常、验收标准；
   - 输出 JSON schema 与人工可读表。
2. 写 `scripts/build-prd-packet.mjs`：从 Markdown 提取标题/约束/验收，生成脱敏包；不调用外部模型。
3. 用一份**可脱敏的真实 PRD/需求草案**跑三遍；每遍单独会话，避免上下文污染。
4. 结果落 `docs/projects/<project>/PRD-REVIEW-<YYYYMMDD>.md` 和 `.json`；记录模型、时间、额度消耗。
5. 人工筛掉“无原文依据”“重复”“不可执行”的发现，保留待复核项。

**Rollback**：删除生成包与结果；不影响源 PRD；额度记录保留。

**Verification**：
- [x] 审稿包不含密钥/手机号/客户真名/合同价。
- [x] 三遍输出都有 `finding_id`、`severity`、`evidence`、`question`、`acceptance`。
- [x] 每条发现能指回原文段落。
- [x] 结果文件有人工筛选标记。

**Exit criteria**：一份 PRD 产出三类结果；至少 10 条可执行发现，且 0 条数据泄露。

**完成记录（2026-11-27 06:00）**：`LIBRETAIL` 试点 PRD 的三份脱敏包同 `source_hash=b99e2190…2f01`；真实 `openai-codex/gpt-6.2-sol` 三遍共 26 条候选（7/10/9，major 17、minor 9），归并 15 组；用户确认“全部按预筛”，15 组 keep + 11 条 merge。`validate-step07-prereview.mjs` 415 项全绿；`check-step07-acceptance.mjs` 35/35，状态 `STEP07_ACCEPTED`。已知限制：三遍 `/side` 复用同一侧会话，上下文未严格隔离，用户已接受并记录；Step 08 必须交叉复核。明细见 `STEP-07-CHECK.md`、`PRD-REVIEW-20261127.md/.json/.raw.md`。

---

### Step 08: 交叉复核与 Owner 裁决 [x]

**Size**: M
**Agent**: strongest

**Context**：GPT 输出不是验收证据。需要 DeepSeek/MiniMax 交叉复核，Owner 裁决，才能进 Review Log。

**Tasks**：
1. 把 Step 07 的候选发现分给 `谷粒·验收`（DeepSeek）和 `谷粒·架构`（MiniMax）各做一次只读复核。
2. 复核只判三类：有无原文依据、是否与事实源矛盾、是否可执行/可验收。
3. 合并去重；每条给 `accept | reject | needs-owner`，附理由。
4. Owner 只裁决 `needs-owner`；裁决结果写 `Decision`，带 `decisionKey` 和 evidence。
5. 把最终结论写回 PRD 的 Review Log，标 `gpt-web` 或 `openai-codex` 来源，不把模型原文当证据。

**Rollback**：复核记录可删；Owner 决策不删，标 `superseded` 保留历史。

**Verification**：
- [ ] 每条候选都有复核结论。
- [ ] `accept` 的条目有原文依据 + 建议验收。
- [ ] Owner 决策有 `decidedBy`、`decidedAt`、`decisionKey`。
- [ ] 没有“模型说通过所以通过”。

**Exit criteria**：候选发现完成合流；Owner 对未决项给出裁决。

**完成记录（2026-11-27 06:24）**：`谷粒·验收`（DeepSeek）与 `谷粒·架构`（MiniMax）各完成 26/26 只读复核；22 条同判、4 条分歧（`DEMAND-001`、`ACCEPTANCE-001`、`BOUNDARY-004`、`BOUNDARY-007`）。复核前 accept 14 / reject 2 / needs-owner 10；Owner 对 7 个 `decisionKey` 全部选 A，最终 accept 23 / reject 3。PRD 正文未改，末尾追加 `## 10. Review Log`，被审正文哈希保持 `D362D419…F0452`；模型原文不当验收证据。明细见 `STEP08-MERGE.md`、`STEP08-OWNER-DECISIONS.md`、`STEP08-RESOLVED.json`。

---

### Step 09: 额度观测与 Kill Switch [x]

**Size**: S
**Agent**: default

**Context**：ChatGPT 方案额度会直接影响 Web 与 Codex 使用；没有观测就会在关键时刻断供。应用周限额是上限，不是独立额度池。

**Tasks**：
1. 建 `docs/projects/DSH-OPS/gpt-usage.jsonl`，字段：`ts, bot, model, purpose, inputChars, outputChars, resultCode, quotaRemaining?, appLimitPct`；不记录正文。
2. 在 DSH 日志中筛 `LOCAL_AGENT_QUOTA`、429、timeout，按日汇总。
3. 写 `scripts/gpt-usage-report.mjs`：输出当日/当周调用数、字符量、失败率；只读。
4. 设 Kill Switch：周额度降至 90%（周预算 10%）、硬停 20%、连续 2 次 429、或 Owner 手动关闭时，`gpt-kill-switch.mjs` 置 `TRIPPED`，`gpt-preflight.mjs` 拒绝新请求；Bot 与凭据保留，UI 停用为人工动作。
5. 在 `GPT-REVIEW-GUARD.md` 写清楚恢复条件：额度重置、Owner 确认、先空跑再恢复。

**Rollback**：停用脚本即可；usage 日志保留。

**Verification**：
- [x] 报告能读出调用数与失败率；`gpt-usage-report.mjs` 返回 3 calls / 0 failed / 0% failure。
- [x] 模拟周剩余 89% 阈值时，开关 `TRIPPED`，`gpt-preflight.mjs` 返回 `GPT_PREFLIGHT_BLOCKED`、EXIT 1；模拟连续 2 次失败同样阻断。
- [x] Kill Switch 不删除凭据或其他 Bot；`state.json` SHA256 前后一致，`谷粒·GPT审稿` 仍在且 `read-only`。

**完成记录（2026-11-27 03:50）**：`gpt-usage-report.mjs` 生成 3 calls / 3 ok / 0 failed / 0% 报告；`gpt-kill-switch.mjs` 真实口径 `ARMED`（周剩余 100%），模拟 89% 与连续 2 次失败均 `TRIPPED`；`gpt-preflight.mjs` 对真实开关 EXIT 0、对 89% 模拟 EXIT 1。`state.json` 前后 SHA256 均为 `A3D590A0…E1B7`，Bot 未被删除或改权限。明细见 `STEP-09-CHECK.md`。

**Exit criteria**：额度可观测、可停、可恢复；不靠记忆判断。Kill Switch 为发送前硬门 + UI 人工停用，不伪称平台原生应用限额。

---

### Step 10: 单项目试点与 Go/No-Go [ ]

**Size**: M
**Agent**: strongest

**Context**：所有设计只有在真实 PRD 上跑一遍才算验证。先一个项目、一个 PRD、一个 Owner，不推广。

**Tasks**：
1. 选一个项目，按 Step 06–09 跑完整链路：认证 → 空跑 → 三遍审稿 → 交叉复核 → Owner 裁决 → 记录。
2. 记录指标：耗时、GPT 调用数、字符量、额度消耗、有效发现数、被 Owner 采纳数、数据泄露数。
3. 访谈 Owner：哪些发现真有用、哪些是废话、哪些问题问得不对。
4. 写 `PILOT-REPORT.md`，给 `GO / NO-GO / ITERATE` 三选一。
5. 只有 `GO` 才把 `谷粒·GPT审稿` 加入标准岗位；`ITERATE` 先改提示词/包结构；`NO-GO` 停用。

**Rollback**：停用 Bot；保留报告与日志；不删除历史。

**Verification**：
- [ ] 试点报告有量化数据，不是主观“感觉不错”。
- [ ] 至少 1 条被 Owner 采纳的发现，能追到原文与验收。
- [ ] 0 条客户数据/密钥泄露。
- [ ] 额度未超过设定上限。

**Exit criteria**：Owner 给出明确 `GO/NO-GO/ITERATE`；没有结论不推广。

---

## State Snapshot

- Step 02 后：`contracts/approval-center.schema.json` 存在；样例含 2 项目、question/approval/decision 各 1；校验脚本可跑。
- Step 03 后：`DSH待确认中心-P1原型.html` 可切项目、显示审批、显示证据；无提交。
- Step 04 后：项目群有 4 个阶段 goal；无 evidence 的 pass 被脚本拒绝。
- Step 06 后：`谷粒·GPT审稿` 存在、无工具、provider 为 `openai-codex`；空跑成功；guard 文档存在。
- Step 09 后：`gpt-usage-report-20261127.json` 可读 3 calls / 0 failed；`gpt-kill-switch.json` `ARMED`；89% 模拟 `TRIPPED`；`gpt-preflight.mjs` 能阻断。
- Step 07 后：`PRD-REVIEW-<date>.md/.json` 存在；三遍输出齐全。
- Step 10 后：`PILOT-REPORT.md` 有 `GO/NO-GO/ITERATE`。

## Dependency Graph

```text
01 升级回归
  └─ 02 数据契约
       ├─ 03 P0 原型
       └─ 04 群目标证据闸门
            └─ 05 记忆隔离
                 └─ 06 GPT 审稿认证与熔断
                      └─ 07 PRD 审稿包
                           └─ 08 交叉复核与裁决
                                └─ 09 额度观测
                                     └─ 10 单项目试点
```

**Parallelizable**：
- 02 与 03 可在 schema 冻结后并行；03 只读快照，不改 schema。
- 04 与 05 可并行；都改文档/配置，不改同一文件。
- 09 可在 07 期间并行搭观测，但不得提前调用外部模型。

## Progress Log

| Step | Status | Notes |
|------|--------|-------|
| 01 | [ ] | 待 UI 回归；安装已成功 |
| 02 | [ ] | — |
| 03 | [ ] | — |
| 04 | [x] | 群目标 G0 面板与 goal 状态机已验收，见 `STEP-04-CHECK.md` |
| 05 | [x] | 记忆分层迁移完成；真实 DM 证明公共岗位单聊不携带项目群记忆，见 `STEP-05-DM-CHECK.md` |
| 06 | [x] | `dsh-codex-subscription@3.2.31` + OAuth + 只读 Bot + 空跑 + 额度快照 + 3 条 usage + 3 条预审 finding，见 `STEP-06-CHECK.md` |
| 07 | [x] | `LIBRETAIL` 试点 PRD 三遍真实审稿，26 条候选 → 15 组；用户确认全部按预筛；机器门 35/35；见 `STEP-07-CHECK.md` |
| 08 | [x] | 26×2 复核、22 同判、4 分歧；Owner 7 决策；最终 23 accept / 3 reject；见 `STEP08-MERGE.md` |
| 09 | [x] | 用量报告 3 calls / 0 failed；Kill Switch `ARMED`，89% 与连续 2 失败模拟均 `TRIPPED`；预检门可阻断；见 `STEP-09-CHECK.md` |
| 10 | [ ] | 目标=独立 book-wholesale；D1/D4 已确认；baseline 已建立；D2 字段/批次/分批/负例已落地；库存池、回填、收货入池、馆配出库已落地；D3 与销售订单待落地 |

## Review Log

- **2026-11-26**：初稿。已按现有 state、升级日志、0.5.8 拆解和 OpenAI 官方额度说明交叉核对；待架构位/验收位独立评审。未把 0.5.8 写成源项目最新版；未把 ChatGPT 方案额度写成免费无限。
- **2026-11-27**：Step 07 完成。`LIBRETAIL` 内部试点 PRD 三遍真实 side 审稿产出 26 条候选（major 17 / minor 9），归并 15 组；用户确认全部按预筛。已知限制：三遍 `/side` 复用侧会话，未严格隔离；不重跑，Step 08 必须交叉复核。未把模型原文当验收证据。
- **2026-11-27**：Step 08 完成。DeepSeek/MiniMax 双路各 26 条复核，22 条同判、4 条分歧；Owner 对 7 个 `decisionKey` 全选 A，最终 23 accept / 3 reject。PRD 正文未改，仅追加 §10 Review Log；模型原文仍不作为验收证据。
- **2026-11-27**：D1/D4 Owner 口径确认。D1 不允许两池互调；D4 馆配与零售同一开票主体、同一税号。D2/D3 维持 Step 08 方向，仍待活库复核、migration 与书目源落地；见 `D1-D4-CONFIRMATION.md`、`DEC-048`。
- **2026-11-27**：架构归属确认。`LIBRETAIL` 继续独立 `book-wholesale`，不并入 GULIERP；数据库为 MySQL `192.168.2.228:63307`，NAS PostgreSQL 不属于本项目。当前无 Git 基线、无 migration、无依赖、活库不通；见 `BOOK-WHOLESALE-TARGET.md`、`DEC-049`。
- **2026-11-27 07:16**：NAS 开机，`book_supply` 活库只读连接成功；MySQL 9.1.0，24 表 / 294 字段 / 41 外键，Prisma 表集合 24/24 对齐。仍无 migration 与依赖；见 `BOOK-SUPPLY-LIVE-CONNECTION.md`、`BOOK-SUPPLY-LIVE-SNAPSHOT.json`。
- **2026-11-27 08:22**：`book-wholesale` baseline 建立。依赖安装、Prisma client 生成、`nest build` 通过；`migrate diff` 为空；`20261127000000_baseline` 已标记 applied；机器验收 33/33 `BASELINE_READY`；Git 初始提交 `598f3d0`。命名规范见 `docs/DB-NAMING-CONVENTION.md`，决策见 `DEC-050`。
- **2026-11-27 08:35**：D2 字段层落地。`purchase_order` 增加 `order_type`（`VARCHAR(32)`，默认 `LIBRARY`）和 `batch_no`（`VARCHAR(64)`，可空，普通索引）；迁移 `20261127090000`、`20261127091500` 已 applied；创建/查询 API 已改；机器验收 46/46 `D2_FIELDS_READY`；Git 提交 `cd1d376`。`LibraryBatch`、收货绑定和负例仍未做。
- **2026-11-27 08:45**：D2 批次层落地。建 `library_batch` 表（`batch_no`、`receipt_id` 唯一，`purchase_order_id` 索引）；确认入库时按图书馆配生成批次，支持一单多批；`purchase_order.batch_no` 只保留首批基准号；分批冒烟 4+6=10，最终 `completed`；活库业务 25 表 / 306 字段 / 44 外键。负例与 `InventoryPool/StockMovement` 仍未做。
- **2026-11-27 08:52**：D2 负例隔离补齐。非法 `orderType` 的入库确认被拒绝，单据保持 `draft`、不建批次、不改库存；同一 ISBN 的两张图书馆配单各自绑定本单批次、批次号不重复。机器验收 62/62 `D2_READY`；Git `1275b0d`。仅剩 `InventoryPool/StockMovement` 库存真相与 D3。
- **2026-11-27 09:05**：库存池与流水落地。新增 `organization`、`inventory_pool`、`stock_movement`；现有库存回填 `LEGACY` 池，book=9 / pool=9，差异 0；收货双写池余额与 `book.stock_qty`；馆配出库按 `batchId` 扣减，余额不足拒绝、重复幂等键不重复扣；验收 44/44 `INVENTORY_READY`；Git `5cf3a47`。销售订单、自动分配、预占、零售出库与 D3 仍未做。
- **2026-11-27 09:20**：D3 与销售分配落地。`marc_record` 20 条 SAMPLE，18 READY / 2 INCOMPLETE，导出 18；`sales_order` 状态 `draft -> confirmed -> allocated -> shipped`，按 `LIB_BATCH` 池先进先出分配，出库同步扣池余额与 `book.stock_qty`；实测入 10 / 分配 6 / 出库 6 / 池余 4，超卖拒绝且半分配 0；验收 49/49 `D3_SALES_READY`；Git `af32eb2`、`ad89b49`。真实书目源、取消释放、预占过期、零售出库、权限隔离与切读仍未做。
- **2026-11-27 09:34**：馆配/零售后端收口。补 `POST /sales-orders/:id/release` 和 `/:id/cancel`，已分配库存可归还，取消自动释放，已出库拒绝取消，释放/取消不写负向流水；状态更新改为条件更新 + 池 `version` 校验。实测释放 4 件后占用回 6，再分配后取消占用回 6、取消流水 0；验收 56/56 `D3_SALES_READY`；Git `bffd00a`；标签 `mvp-close-20261127`。前端预览、权限、真实书目源、零售出库与切读列为 P1，不阻塞冻结。
- **2026-11-27 10:55**：Guli Bot 目标底座改为原版 `Fei-Craft/DS-Bot v0.3.10`（commit `d104d9c`，2026-11-22，Apache-2.0），当前鱼鱼 0.5.8 仅作对照与经验来源。原版 v0.3.10 需先在当前 `dsh 0.2.2-rc.5` 上验兼容；鱼鱼经验移植为人格/协作/角色/群聊规则，meta-kim 经验拆为记忆、技能 lessons、审批门禁、审计台账和任务板，必要时再接 MateClaw sidecar。P1.0 仍只读，独立 profile 开发，失败回退鱼鱼 0.5.8。

---

## Operational References

### Plan Mutation

- **Split**：Step N → Na/Nb；更新依赖图，在 Progress Log 记原因。
- **Insert**：用字母后缀（05a），不重排全表；新步骤必须能冷启动。
- **Skip**：标 `[SKIP]` + 原因，不删除。
- **Reorder**：只在依赖图允许时做；确认没有步骤读取后置步骤产物。
- **Abandon**：标 `## Status: ABANDONED — 原因`，保留文件。
- **Scope change**：影响 >50% 剩余步骤时，先问 Owner 是继续变异还是新开计划。

### Resumption

1. 读本文件的目标、约束、不变量、依赖图。
2. 读 Progress Log，找最后一个 `[x]` 和 `[>]`。
3. 若 `[>]`，按 Exit criteria 核对文件/数据库状态，未达标则继续。
4. 读 Review Log，避免重试已知失败。
5. 从第一个 `[ ]` 或 `[>]` 继续，不重跑 `[x]`/`[SKIP]`。
