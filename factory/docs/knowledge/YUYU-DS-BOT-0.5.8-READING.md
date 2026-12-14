# 鱼鱼 DS-Bot 0.5.8 架构拆解（供 LIBRETAIL / DSH 借鉴）

来源（已实际拉取源码，非只看 README）：

- `@yuyu/plugin-market@0.2.5`，commit `7224e067d6ec75be0a9ee2fb7f86554f13fe6552`
- `ds-bot@0.5.8`，commit `bc0ce3a7f52b272eb695931b238146da9608fbbf`
- 索引：`https://fan-geo.com:8443/plugins/index.json`
- 2026-11-26 已把本机 profile 升级为**二开版 0.5.8**（本地 tgz）；源项目仍是 `0.3.10`。升级前 `~/.dsh` 已全量备份，回归结果见 `../projects/DSH-OPS/DSH-UPGRADE-REPORT-0.5.8.md`。

## 一句话判断

0.5.8 不是“鱼鱼市场 0.1.7”那种 10KB 渲染器，而是一个约 5MB、50 个 host 模块的完整 Bot 团队运行时。它最值得抄的不是 UI，而是四件事：**项目群目标状态机、三层记忆作用域、审批/提问聚合、上下文交接**。

## 架构分层

```text
DSH 宿主
  └─ ds-bot 插件（index.js 只做模块装配）
       ├─ 50 个 host 模块，按固定顺序 install(rt)
       ├─ 每个 Bot = 一个 dsh root Session
       ├─ 每个群 = 每个成员一个隐藏 Session
       ├─ state.json + ledger/*.jsonl + handoff-results/
       ├─ memory/bots | groups | team + journal + snapshots
       ├─ goals / approvals / handoffs / steward / privacy
       └─ capabilities / browser / computer / local-agents / IM / office
```

关键设计：

- `index.js` 不是业务大杂烩，而是模块注册表；每个模块 `install(rt)`，运行时通过 `rt` 调用，不在安装期互相调用。
- 模块顺序有语义：`privacy` 在工具 hook 前，`usage` 在改写请求的 listener 后；顺序写死，不靠“碰巧”。
- 热重载会 `adoptLiveWork()`，把还在跑的子 agent/任务接回来；不会因为插件被替换而丢掉进行中的活。
- `seedDocs()` 只在用户 home 首次写入规则文件，不覆盖已有文件；适合做项目模板的“一次性播种”。

## 四套可直接借用的机制

### 1. 群目标（group_goal）：阶段 + 验收 + 证据

- 目标状态：`drafting → active → paused → complete / stopped`。
- 每个 stage 必须有 `acceptance`；`pass` 必须提交 `evidence`，证据最长 2000 字；没证据不能过关。
- 全部 stage pass 后才能 `complete`，complete 还要 `summary + evidence`。
- 任务状态：`pending → working → reported → done`；可 `rework` 并写原因。
- `goal` 存在 room 上，历史目标进 `pastGoals`，最多保留 5 个。

**对 LIBRETAIL 的用法**：把蓝图 12 步映射成 3–5 个 group goal 阶段，不要让“完成”靠聊天口头说。每个阶段 pass 必须带：

- 变更文件路径；
- 测试/构建输出摘要；
- 关键表/接口的对账结果；
- 验收位的 PASS/REJECT 原文。

这正好补上 P0 只读原型缺的“证据闸门”。

### 2. 三层记忆：Bot / Group / Team

- `memory/bots/<botId>/`：Bot 跨所有会话的通用方法、偏好、教训。
- `memory/groups/<groupId>/`：只在某个群内读，项目事实、价格口径、客户决策放这里。
- `memory/team/`：所有 Bot 都读的全局规则。
- 群记忆只在该群的成员会话里出现；Bot 的直接单聊读不到别的群记忆。
- 记忆审查在每轮后自动跑，不依赖 Bot 主动 `remember`；写入有 journal（改前/改后），可撤销。
- 密钥/Token 形状的条目直接拒绝；记忆是数据，不是指令。

**对多项目并行的结论**：

- 公共岗位的 Bot 记忆只放“方法”（怎么写采购单、怎么验库存），不放项目价格/库存/客户。
- 每个项目一个群，项目事实进 `groups/<groupId>/MEMORY.md`。
- 同一公共 Bot 不要用直接单聊同时跑 2–3 个项目；直接单聊没有项目边界。
- 如果必须复用同一 Bot，至少让它在项目群里工作，并把 `projectId` 写进问题/决策/任务；Bot 级记忆仍然共享，不能放项目事实。

### 3. 审批/提问聚合：隐藏 Session 会吞卡

`approvals.js` 解决了一个和 P0 完全同类的问题：

- 群成员的 Session 是隐藏的，DSH 原生审批卡不会显示在群里，turn 会一直等。
- DS-Bot 自己接 `approval/request`，从群聊里回答；自己的单聊则和 DSH 原生卡“赛跑”，谁先答谁生效，另一张撤回。
- 审批有 `open / settled` 事件，前端可以聚合展示。

**对 P0 的修正**：待确认中心不能只收 `questions`，还要收 `approvals`。两类都带：

- `projectId`
- `sourceBotId / groupId`
- `blockingSince`
- `options + default`
- `answerEndpoint`
- `supersededBy`

否则用户仍然会遇到“卡在某个 Bot 里，不点进去看不见”。

### 4. 交接与上下文：短摘要进 state，全文进文件

- 一次 Bot 间交付是一个 `work`；结果超过 2000 字就写 `handoff-results/<id>.txt`，`state.json` 只留开头。
- 结果文件在答案真正送达后才删除；重启后还能恢复。
- `steward.js` 是独立小模型调用，判断当前对话是“继续干”还是“到停点”：
  - 继续干：原地压缩成 checkpoint；
  - 到停点：写 handoff note，开新 part。
- 旧 part 进 SQLite FTS5 全文索引，`read_own_chat` 可查；不是简单截断。

**对 LIBRETAIL 的用法**：

- `taskctl`/ledger 的交付不要只存 2KB 摘要；全文落文件，回执带 sha256。
- 长项目不要把所有历史塞进上下文；每个 Step 结束生成 checkpoint + 下一步 handoff。
- 复审读原件文件，不读被截断的投递副本。

## 其他可借点

| 机制 | 做法 | 对我们的意义 |
|---|---|---|
| 单写者锁 | `state.lock` + pid/host/heartbeat；第二个 DSH 只读 | 防止两个窗口同时写坏 Bot 数据 |
| 原子写 | `replaceFile` 临时文件 + rename | 库存/结算/任务状态落盘同理 |
| 私有 Bot | 关掉工具读取、检查文件路径、外发审批 | 注意：shell 仍可读账号可读文件，不是硬隔离 |
| 密钥卡 | Bot 不见值，注入 `DSH_SECRET_<NAME>`，日志/请求前掩码 | 不要把 Key 写进角色说明或 state |
| 工具按 Bot scope | 团队工具不全局注册，只挂到每个 Bot Session | 公共岗位能力不能污染所有会话 |
| 本地 Agent 适配 | ACP/Claude/Codex/MCP 统一 adapter | 可把外部 CLI 当“执行器”，但要有超时/权限/回执 |
| 更新卡 | 只提示，不自动装；校验 DSH 版本 | 插件升级走人确认，不后台自动更新 |
| 用量统计 | 按时间/Bot/模型统计 token | 模型分工不能只看“设定”，要看真实消耗 |

## 不建议照抄

- 50 个模块是成熟产品的厚度，不是我们项目的起点；LIBRETAIL 仍是模块化单体，不要拆 50 个 host 模块。
- 群聊不是项目管理系统；它没有 `projectId` 的硬约束，仍要我们补。
- 私有 Bot 不是安全边界；shell 仍能读账号可读的文件。敏感项目要独立 OS 用户/容器。
- 浏览器自动化不能解决 GPT 网页版的条款/限流问题；优先用 `dsh-chatgpt-plan` 的官方 Sign in with ChatGPT 通道，仍只做受控审稿，不做自动 worker。
- 自动更新、自动安装、自动发布都不抄；保持人确认。

## 对当前蓝图的直接修改建议

1. **Step 02**：待确认中心同时聚合 `question + approval`；加 `projectId` 过滤；加 group goal 的阶段证据。
2. **Step 11**：验收 harness 的 PASS 必须带证据路径/命令输出；没有证据不允许 `complete`。
3. **模型分工**：MiniMax 主力、DeepSeek 验收的设定不变；但用 `usage` 统计验证真实调用，不靠 UI 显示。
4. **升级策略**：已于 2026-11-26 升级到二开版 0.5.8（备份 `D:\guli\backups\dsh-before-dsbot-0.5.8-20261126-205715`）；仍需 UI 回归，模型选择注入警告未清。

## 版本/兼容备注

- `@yuyu/plugin-market@0.2.5` 的 `engines.dsh` 是 `>=0.2.2-rc.5 <0.3.0-0`，本机 DSH 是 `0.2.2-rc.5`，版本窗口内。
- 市场包依赖内联 `@deepseek-ai/dsh-plugin-market@0.2.2-rc.5` 和 `@deepseek-ai/dsh-client-ui-plugin-market@0.2.2-rc.5`。
- 安装源是 `git+https://fan-geo.com:8443/plugins-git/yuyu-plugin-market.git#7224e...`；本机有 `git 2.53.0`，但 DSH 插件安装器实际走 pnpm/codeload，缺 git 时可用 HTTPS tarball/索引绕过，不要卡在 git。
