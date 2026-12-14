# Step 04 群目标阶段与证据闸门 — 验收记录

- 时间：2026-11-26 23:39–23:52（Asia/Shanghai）
- 结论：**通过**。6 项 Verification 全部满足；真实群 goal 已写入并在 DSH 中显示；证据闸门对正反例给出了预期退出码。
- 验收对象：`ds-bot@0.5.8` 二开版 DSH，room「图书馆配·项目组」。
- 产物目录：`docs/projects/DSH-OPS/`。

## 一、四阶段与任务映射

`GOAL-GATE.md` 定义 G0–G3；`goal-gate.tasks.json` 定义 14 个任务的成员、权重、合同/计划/复审/lessons 路径；真实 goal 的 stage id 为 `s1–s4`，脚本从 stage title 提取 `G0–G3` 对齐任务元数据。

| stage | 标题 | acceptance | 任务 | 权重分布 |
|---|---|---|---|---|
| s1 | G0 事实与基线 | 5 条 | t1–t3 | heavy 2 / light 1 |
| s2 | G1 数据与库存底座 | 5 条 | t4–t6 | heavy 2 / standard 1 |
| s3 | G2 馆配主链路 | 5 条 | t7–t10 | heavy 2 / standard 2 |
| s4 | G3 零售与结算 | 5 条 | t11–t14 | heavy 1 / standard 3 |

整体权重：heavy 7、standard 6、light 1。standard/heavy 均要求 `CONTRACT.md`、`PLAN.md`、`review.json`；heavy 合同先行。

## 二、真实群 goal 写入

写入前 DSH 仍在运行并持有 `state.lock`。处理顺序：

1. 关闭 DSH 窗口，确认 5 个进程仍驻留后，结束 `DeepSeek Harness` 进程。
2. 备份 `C:\Users\Administrator\.dsh\bot\state.json`：
   - 备份文件：`state.json.bak-20261126-153928-before-step04-goal`（本机 23:39）
   - 大小 62,461 bytes
   - SHA256 `8fcf33a908ab84a6bfa39cac5ace82906937e60ca41e34e66332d3121a4b3f88`
3. 用一次性脚本把 `GOAL-LIBRETAIL.json` 的 `goal` 挂到 room `session-668cef35-cde8-4d65-b64f-641ed8f3090b`；写入前检查该 room 没有已有 goal，写入后回读校验 `goal.id`。
4. 重新启动 DSH；旧锁 pid 已死，DSH 自行接管并写入新锁。重启后 goal 仍在。

真实 state 核对结果：

```text
Room      : 图书馆配·项目组
GoalId    : goal-libretail-20261126
Status    : active
Title     : 图书馆配 MVP 四阶段推进
Current   : 0
Stages    : 4
Tasks     : 14
PastGoals : 0
```

说明：本轮不是通过 DSH「+ → Set a goal」交互创建；加号菜单/目标入口未稳定出现，因此改用“停进程→备份→注入→重启回读”的一次性受控写入。该脚本只用于本次，不作为常规写 state 通道。

复核：`GOAL-LIBRETAIL.json` 的 `goal` 与 state 内 room goal 做 JSON 全量比较，结果为 `deepEqual=true`；四个 stage 标题依次为 `G0 事实与基线 | G1 数据与库存底座 | G2 馆配主链路 | G3 零售与结算`。

## 三、证据闸门正反例

命令统一在 `D:\guli\projects\guli-factory` 下执行：

```powershell
node scripts/check-goal-evidence.mjs --fixture <goal> --tasks <tasks> --strict
```

| 用例 | fixture | 任务映射 | 预期 | 实测 |
|---|---|---|---|---|
| 完整 PASS | `goal-pass.json` | `tasks-fixture.json` | 0 | **0** |
| pass 无 evidence | `goal-empty-evidence.json` | `tasks-fixture.json` | 1 | **1**，报“pass 缺 evidence” |
| 标准单缺复审 | `goal-pass.json` | `tasks-missing-review.json` | 1 | **1**，报 `review.json` 不存在 |
| lessons 不足 | `goal-pass.json` | `tasks-short-lessons.json` | 1 | **1**，报“Evolution 实质条目 2/3” |

完整 PASS 的实测输出：

```text
[图书馆配·项目组] goal=complete G1 数据与库存底座（夹具）
  stages 1 / passed 1 / current 0
  - passed  G1 数据与库存底座  evidence=有
✅ goal-evidence 检查通过
   检查 1 个已通过阶段；阻断 0；警告 0
```

真实 state 的实测输出：

```text
[图书馆配·项目组] goal=active 图书馆配 MVP 四阶段推进
  stages 4 / passed 0 / current 0
  - active  G0 事实与基线
  - pending G1 数据与库存底座
  - pending G2 馆配主链路
  - pending G3 零售与结算
✅ goal-evidence 检查通过
   检查 0 个已通过阶段；阻断 0；警告 0
```

`--strict` 对真实 goal 也通过；当前没有已 pass 阶段，因此不会误报缺证据。

## 四、项目群 UI 验收

截图：`docs/projects/DSH-OPS/evidence/STEP-04-goal-ui.png`

可见内容：

- 群标题「图书馆配 MVP 四阶段推进」，右上角 `1/4`。
- 当前阶段条「G0 事实与基线」。
- 展开后四个阶段页签 `1 2 3 4`。
- G0 的 5 条完成标准，以及 t1–t3 三条任务及责任人（大鱼、谷粒·产品、谷粒·架构）。
- 面板底部有“暂停/停止”按钮，说明 goal 是 active 状态，不是静态展示。

UI 与 state 一致：`current=0`、`stages=4`、stage 1 为 `active`、后三阶段 `pending`。

## 五、Verification 对账

- [x] 四个阶段都有 acceptance 和 evidence 类型 — `GOAL-GATE.md` + 真实 goal 每阶段 5 条 acceptance。
- [x] 无 evidence 的 pass 退出 1 — `goal-empty-evidence.json` 实测 1。
- [x] 标准单缺 review 退出 1；补齐 PASS 后 0 — `tasks-missing-review.json` 实测 1，`goal-pass.json` 实测 0。
- [x] lessons 少于 3 条实质沉淀退出 1 — `tasks-short-lessons.json` 实测 1。
- [x] 有 evidence 的 pass 退出 0 — `goal-pass.json` 实测 0。
- [x] 项目群 UI 能看到阶段与当前状态 — 见第四节截图与 state 回读。

## 六、回滚

1. 关闭 DSH，结束 `DeepSeek Harness` 进程。
2. 用备份覆盖：`Copy-Item 'C:\Users\Administrator\.dsh\bot\state.json.bak-20261126-153928-before-step04-goal' 'C:\Users\Administrator\.dsh\bot\state.json' -Force`。
3. 删除 `docs/projects/DSH-OPS/evidence/STEP-04-goal-ui.png`（可选）。
4. 保留 `GOAL-GATE.md`、`goal-gate.tasks.json`、`GOAL-LIBRETAIL.json` 和检查脚本，供后续步骤复用；不删除历史 goal。
5. 若只撤 goal 而不回滚整个 state，可在 UI 中把 goal 标为 `paused`；本轮不推荐直接改 state。

## 七、文件与哈希

| 文件 | bytes | SHA256 |
|---|---:|---|
| `docs/projects/DSH-OPS/GOAL-GATE.md` | 9,285 | `96f72d026cf5d69f85b9c01c632199bbfe192d81f491bcfd9b053f7dc41f7163` |
| `docs/projects/DSH-OPS/goal-gate.tasks.json` | 7,411 | `2c1c50688ef3aca038814baf1ab0fcd27ba6fea8e19b6274b2fe044fab453276` |
| `docs/projects/DSH-OPS/GOAL-LIBRETAIL.json` | 6,631 | `e02f1fec3b9495009bb01cb14239579cdfc11ac51af9554b760c4b4981cb7352` |
| `scripts/check-goal-evidence.mjs` | 12,980 | `7980a63e5cb4d06d80c9f903c302ad0e55d25f2ae857046fcb13d02c2a0a47a1` |
| `docs/projects/DSH-OPS/evidence/STEP-04-goal-ui.png` | 138,358 | `8422d91be6686f4e93723b5f1848e26657f0191ea328850c18157a17bfcaed0f` |
| `C:\Users\Administrator\.dsh\bot\state.json`（写入后） | 79,007 | `961c77a3f4fd78d078ad5c482911c3943a5e61a4bf59dc82674b7d06b67231d3` |

## 八、已知边界

- goal 是真实 0.5.8 结构，但阶段 2–4 的页面内容只做了状态与页签存在性核对，没有逐页点开核对每条 acceptance 文案；文案以 state 回读为准。
- 当前没有 G0 evidence；G0 尚未 pass。Step 04 只验证“闸门能拦住无证据 pass”，不代替 G0 的真实执行。
- 直接注入 state 依赖“先停进程、再备份、再写、再重启”的顺序；若 DSH 正在运行，不得直接改 `state.json`。
- 备份文件保留在 `.dsh\bot` 下；是否清理由 Owner 决定。
