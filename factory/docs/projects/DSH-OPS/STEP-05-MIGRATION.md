# Step 05 记忆分层与项目隔离 — 迁移与验收记录

- 时间：2026-11-26 23:56–00:05（Asia/Shanghai）
- 结论：**通过**。记忆分层、项目事实迁移、公共岗位进场规则、单聊/群聊读取边界四项 Verification 均满足。
- 范围：DSH `C:\Users\Administrator\.dsh\bot`，两个群：`谷粒官网`、`图书馆配·项目组`。

## 一、迁移前盘点

Bot 私有记忆目录中只有「大鱼」有 `MEMORY.md`（963 bytes，4 条）；其余 8 个 Bot 没有私有记忆文件。4 条内容及去向：

| 原条目 | 类型 | 去向 |
|---|---|---|
| `09a7` 谷粒官网三人团队与模型分审 | 项目事实（谷粒官网） | 移到 `groups/session-79e...` |
| `4b74` 图书馆配项目组 6 人、当前只做需求/架构/验收 | 项目事实（图书馆配） | 移到 `groups/session-668...`，补上 goal 四阶段 |
| `51a5` 验收与写手用不同模型家族 | 全局规则 | 移到 `team/shared.md` |
| `0e8d` 收到“停止开发”立即停手 | 全局规则 | 移到 `team/shared.md` |

Bot 私有记忆没有客户名、报价、合同号、库存数字条目；本轮不存在可迁的价格/合同事实。图书馆配的路线、分工、语言要求原本就在群记忆里，保留不动。

迁移前原文件已归档：

- `memory/archive/step05-bot-memory-session-ef28b2c7-20261126.md`
- SHA256 `e28dfb35bba0d0f5405f885576a01a6bc6655a0760b5d3332fcf873c3f0a2b92`
- 原文件 963 bytes，迁移后 Bot `MEMORY.md` 19 bytes，只剩 `# Memory` 和空 Index。

## 二、迁移后三层记忆

### Bot 私有

- 大鱼：`MEMORY.md` 已清空项目事实，当前只有空 Index；后续只放方法、提示词和个人工作笔记。
- 其余 8 个 Bot：没有私有 `MEMORY.md`；不新建空文件，避免假记忆。
- 旧记忆快照中两个含「谷粒官网」的 `session-5bcc...`、`session-7d88...` 已移出 `snapshots/`，归档到 `memory/archive/step05-stale-snapshots/`，防止旧快照继续注入。

### 群共享

`图书馆配·项目组`（`memory/groups/session-668cef35-cde8-4d65-b64f-641ed8f3090b/MEMORY.md`，1,546 bytes）新增：

- `4b74`：项目组 6 人；当前先做需求/架构/验收落位，代码开发按 `goal-libretail-20261126` 四阶段推进。
- `9f3a`：群目标为 `goal-libretail-20261126`「图书馆配 MVP 四阶段推进」：G0 → G1 → G2 → G3；状态、审批、证据以台账和 goal 为准。

原有路线、分工、语言要求三条保留。

`谷粒官网`（`memory/groups/session-79e3514b-b8a5-4eb8-a246-a9f395548d8a/MEMORY.md`，560 bytes）新增：

- `09a7`：谷粒官网三人团队与模型分审关系。

原有“缺联系方式/地址/报价口径/案例/域名，不得编造”保留。

### 团队全局

`memory/team/shared.md`（1,445 bytes）新增：

- `51a5`：验收 Bot 与写手用不同模型家族。
- `0e8d`：收到“停止开发”立即停手，不删除、不部署、不发布。
- `7c1d`：公共岗位接活必须带 `projectId`；没有则拒绝或回问；单聊只做方法咨询，不读取/搬运项目 group memory；项目事实只写对应群记忆，绝不写 Bot 私有记忆。

`memory/team/MEMORY.md` 仍只作为 Index 指向 `[[shared]]`，不重复存项目事实。

## 三、公共岗位进场规则

9 个 Bot 的 `instructions` 都追加了同一段，均包含：

- 接活必须带 `projectId`；没有 `projectId` 的任务拒绝执行或回问，不猜、不代填。
- 项目事实只在对应项目群讨论；直接单聊只做方法咨询，不读取、不搬运项目 group memory。
- 项目事实只写入对应项目群记忆；绝不写入 Bot 私有记忆，也不在单聊里保存项目事实。
- 项目状态、审批、决策、证据以 `taskctl`/台账和群 goal 为准。

同步更新 8 个角色说明文件：

`docs/agents/roles/plan-01.md`、`exec-01.md`、`review-01.md`、`product-libretail.md`、`supply-libretail.md`、`retail-libretail.md`、`arch-libretail.md`、`qa-libretail.md`。

## 四、单聊读取边界

`ds-bot@0.5.8` 的实际路径：

- `memory.js:869`：`const roomId = roomIdOf(agent.id)`，Bot 单聊没有群归属，`roomId` 为 `undefined`。
- `memory.js:873–875`：只有 `roomId !== undefined` 且当前 Bot 是群成员时，才生成 `groupSnapshot` 并前置注入。
- `memory.js:897`：自动 recall 的 scopes 只在 `roomId` 存在时加入 `groupScope(roomId)`；单聊只有 Bot 私有与 team。

因此单聊拿不到群记忆；不是靠提示词约束，是注入路径本身没有 group scope。检查脚本同时校验这段源码和实际数据，防止以后改坏。

## 五、检查结果

命令：

```powershell
Set-Location 'D:\guli\projects\guli-factory'
node scripts/check-memory-isolation.mjs
```

实测：

```text
state=C:\Users\Administrator\.dsh\bot\state.json
memory=C:\Users\Administrator\.dsh\bot\memory
bots=9 rooms=2 projectTerms=8
✅ 记忆隔离检查通过
    Bot 私有记忆无项目词；群记忆有项目事实；团队记忆有 projectId 规则；源码有 roomId/成员守卫。
EXIT=0
```

检查项：

1. 所有 Bot 私有 `.md` 不含项目名、群 ID、goal ID、客户/价格/合同字段。
2. `snapshots/*.md` 不含上述项目词；两个旧快照已归档。
3. 图书馆配群记忆含 `goal-libretail-20261126` 与 `4b74`；谷粒官网群记忆含 `09a7`。
4. `team/shared.md` 含 `projectId` 与 `7c1d`。
5. 9 个 Bot 指令均含 `接活必须带 \`projectId\`` 与 `直接单聊只做方法咨询`。
6. `memory.js` 仍有 `roomIdOf(agent.id)`、成员判断和 `groupSnapshot` 注入守卫。

## 六、Verification 对账

- [x] 任意 Bot 单聊读不到别的项目 group memory — 注入路径只用 `roomId` + 群成员；数据侧 Bot 私有记忆和快照均无项目词。
- [x] 项目群内能读到本项目事实 — 图书馆配群含 `4b74`、`9f3a`；谷粒官网群含 `09a7`。
- [x] Bot memory 中没有客户名/价格/合同号 — 迁移后 Bot 私有记忆为空；检查脚本扫描客户/报价/合同字段为 0。
- [x] 迁移清单可追溯 — 本文第一节、`journal.jsonl` 10 条 add/remove、原文件归档和两份备份均保留。

## 七、Journal 与备份

Journal 追加 11 条（2026-11-26T15:57:43Z 起）：

- 群 668：add `4b74`、`9f3a`
- 群 79e：add `09a7`
- team：add `51a5`、`0e8d`、`7c1d`
- bot：remove `09a7`、`4b74`、`51a5`、`0e8d`
- team：replace `7c1d`，补上“项目事实不写 Bot 私有记忆”

总计 add/remove 10 条 + replace 1 条。

备份：

- `state.json.bak-20261126-235657-before-step05`（79,007 bytes，SHA256 `961c77a3f4fd78d078ad5c482911c3943a5e61a4bf59dc82674b7d06b67231d3`）
- `memory.bak-20261126-235657-before-step05/`（54 files，完整目录副本）

## 八、文件哈希

| 文件 | bytes | SHA256 |
|---|---:|---|
| Bot `MEMORY.md`（迁移后） | 19 | `b67bfcb8b31b9320dc1fef8e5bbc13d1ae891683fa5d54676ba367c20f696a2a` |
| 图书馆配群 `MEMORY.md` | 1,546 | `3b73fd690a92751026304c515af72994f6214e0d9072c562618be62c39f72e52` |
| 谷粒官网群 `MEMORY.md` | 560 | `e227c5a197a21e41ff7fb24b9dc49f24c6643754d0b3c4e9eea5ef0334e99e2c` |
| `team/shared.md` | 1,486 | `1fde763360ec717c274db3bd45b3c54a86cb9c16d6c0c873ebe70bc40ac8198a` |
| `journal.jsonl` | 33,761 | `c5526f303c227fdfdc649d474c4ab0a674cb4619309258b9a9510d22e277276f` |
| `state.json`（指令追加后） | 83,514 | `561713bb14f603e79afdb94b5542f155c5ba43831bd61c71c977dc5996eafb1e` |

## 九、回滚

1. 关闭 DSH，结束 `DeepSeek Harness` 进程。
2. 恢复 state：`Copy-Item 'C:\Users\Administrator\.dsh\bot\state.json.bak-20261126-235657-before-step05' 'C:\Users\Administrator\.dsh\bot\state.json' -Force`。
3. 恢复记忆目录：先改名当前 `memory` 为 `memory.after-step05`，再把 `memory.bak-20261126-235657-before-step05` 复制回 `memory`。
4. 重启 DSH。原文件、journal 和旧快照备份均在，不删除历史。

## 十、边界

- 2026-11-27 00:31 已补一条真实 DM（`谷粒·供应链`），确认模型真实调用且读不到项目群目标；`llmMs=8192`、`outputTokens=818`。明细见 `STEP-05-DM-CHECK.md`。本次 DM 不改变记忆文件，只验证单聊边界。
- 6 个图书馆配岗位的 `instructions` 仍保留本项目业务域描述；这是岗位模板内容，不是记忆事实。若未来复用到别的项目，应复制角色模板并替换项目段，而不是让同一 Bot 跨项目读记忆。
- 群记忆已经含 goal 链接与团队信息；真正的客户名/价格/合同号要等业务数据进场后再写入本项目群，不写 Bot 私有记忆。
