# Guli Bot P1.0 验收标准

- 阶段：P1.0 真实只读
- 基线 UI：`P1-simple`
- 目标底座：原版 `Fei-Craft/DS-Bot v0.3.10`（commit `d104d9c`）+ 已有 `0.3.10-guli.1` 源码二开线 + **单包 Guli 插件 `guli-bot`**
- 安装形态：最终只安装 1 个 DSH 插件 `guli-bot`；不是 `ds-bot` + `guli-bot` 两个插件，也不直接改 `node_modules`
- 目标：用真实 `state.json` 驱动已定稿界面，不写回、不改 DSH 状态
- 当前鱼鱼 Bot 0.5.8：只作对照与经验来源，不作为 P1.0 验收底座
- 通过前提：先完成 `GULI-BOT-P1-GAP.md` 中的 G3 / G11，并复验 `0.3.10-guli.1` 源码线在当前 `dsh 0.2.2-rc.5` 可加载

## 1. 通过条件

| 编号 | 检查项 | 通过标准 | 证据 |
|---|---|---|---|
| A1 | UI 基线 | 页面结构是 P1-simple 三栏，不是旧 P1 的队列概览版 | 1600 截图 + DOM 结构 |
| A2 | 品牌 | 页面可见区域只出现 `Guli Bot`，不出现 `DS Bot`、`鱼鱼 Bot` | 文本扫描 |
| A3 | 真实数据 | 数据来自真实 `state.json` 或 DSH 只读接口，页面无内嵌 demo `DATA` | 源码 + 请求记录 |
| A4 | 项目/群 | 项目数、群数、Owner 与真实状态一致 | 状态快照对比 |
| A5 | 卡片 | 待处理卡数量、类型、标题与真实状态一致；关闭卡不进入待处理 | 逐卡对照 |
| A6 | 自检条 | 项目、待处理、问题、审批、决策、证据、闸门通过、缺证据均为现算 | 改 fixture 后数字同步变化 |
| A7 | 闸门 | 八个阶段完整显示，通过/缺失状态与证据一致 | 闸门明细截图 |
| A8 | 证据 | sha256 显示前 12 位；引用文件存在；缺证据写具体原因 | 证据清单 + 文件校验 |
| A9 | 只读 | 无提交按钮、无表单、无 POST/PUT/PATCH；刷新后状态哈希不变 | 请求日志 + 前后 SHA256 |
| A10 | 错误态 | 状态文件缺失/损坏时显示明确错误，不显示假卡片 | 负例截图 |
| A11 | 手机 | 390×844 无横向溢出，点卡片能打开全屏详情 | 手机截图 |
| A12 | 性能 | 本地冷加载到可交互不超过 2 秒 | 计时记录 |
| A13 | 不回写 | DSH 现有 room、bot、session 数量与验收前一致 | 前后统计 |
| A14 | 升级契约 | `dsh 0.2.2-rc.5 + 原版 DS-Bot v0.3.10 + 0.3.10-guli.1 源码线 + Guli 插件` fixture 通过适配层测试；字段缺失时失败并指出字段 | 契约测试日志 |

## 2. 拒绝条件

出现任一项，P1.0 不通过：

1. 仍然使用页面内嵌 demo `DATA`，只换了标题和颜色。
2. 只交了截图，没有真实状态快照和前后哈希。
3. 待处理卡数量靠写死，切换项目不联动。
4. 缺证据用“未完成”三个字糊过去，没有具体原因。
5. 为了凑数伪造证据文件或 sha256。
6. 页面能提交、能审批，但声称“只读阶段”。
7. 直接改 `state.json` 做演示，验收后不还原。
8. 前端把 `client.js` 整包复制成 Guli 版，没有升级路径。
9. 390 宽出现横向滚动，或详情页无法关闭。
10. 只验证鱼鱼 0.5.8 或旧 0.3.10-guli.1 补丁，不在原版 v0.3.10 + Guli 插件上跑契约。

## 3. 验收证据包

建议输出：

```text
GULI-BOT-P1-ACCEPTANCE.json
GULI-BOT-P1-ACCEPTANCE.md
state-before.sha256
state-after.sha256
state-counts.json
screenshots/p1-1600.png
screenshots/p1-390.png
screenshots/p1-detail-390.png
adapter-contract.log
```

JSON 至少包含：

- DSH 宿主：`dsh 0.2.2-rc.5`
- 插件底座：原版 `Fei-Craft/DS-Bot v0.3.10`，commit `d104d9c`，Apache-2.0
- 源码二开线：`0.3.10-guli.1`，6 个 host 文件，170 insertions / 4 deletions，无 UI
- Guli 插件：本地产物版本与 SHA256
- 对照环境：鱼鱼 Bot 0.5.8，仅作参考，不写入验收结论
- 上游风险：原版 README 标注 tested with `dsh 0.2.2-rc.1`；已有 0.3.10-guli.1 运行先例，但仍需在当前 `0.2.2-rc.5` 复验
- 状态文件路径、大小、revision、SHA256
- 项目/群/卡/证据计数
- 每项 A1–A14 的 `pass/fail` 与证据路径
- 请求日志：写请求数量必须为 0
- 回滚方式

## 4. 验收顺序

1. 备份 `state.json`，记录 SHA256。
2. 启动只读适配层，加载真实状态。
3. 跑契约测试：projects / rooms / cards / gates / evidence 五组 fixture。
4. 截 1600、390、390 详情三张图。
5. 发一次刷新，确认状态哈希不变、无写请求。
6. 统计 room / bot / session 数量，与验收前对比。
7. 生成 JSON / MD 验收包。
8. 任一项失败，回到差距清单修，不进入 P1.1。

## 5. P1.0 边界

P1.0 只证明“真实数据能驱动已定稿界面，且绝对只读”。它不证明：

- 能提交回答
- 能审批通过/打回
- 能写回 DSH
- 有权限控制
- 能替代 DSH 原工作台

这些属于 P1.1 及以后，不能在 P1.0 验收里混过去。

## 6. P1.0 实测结论（2026-11-27）

结论：**P1.0 通过，带 3 条范围说明**。机器可读版见 `GULI-BOT-P1-ACCEPTANCE.json`。

| 编号 | 实测结果 | 关键证据 |
|---|---|---|
| A1 | 通过 | 真实 DSH 面板内为 P1-simple 三栏；`dsh-web-guli.png`、`GULI-P1-live-1600.png` |
| A2 | 通过（插件页） | 插件页文本扫描 `DS Bot=0`、`鱼鱼 Bot=0`；DSH 外层侧栏仍保留既有工作区名 `DS Bot`，不属于插件 UI，未改状态 |
| A3 | 通过 | 模板 `DATA` 为 `__GULI_SNAPSHOT__`；demo 文本 0；API 返回 revision 1064 |
| A4 | 通过 | state rooms=2、bots=10；snapshot projects=2；GULI-SITE / LIBRETAIL |
| A5 | 通过 | 只映射 3 条 `reported` 任务；11 条 `pending` 不生成卡片 |
| A6 | 通过 | live 自检 2/3/0/3/0/1/5/24/19；独立 fixture 变为 1/1/0/1/0/0/2/8/0 |
| A7 | 通过 | 每卡 8 个闸门，共 24；第一张 3/8，其余 1/8，总计 5/24 |
| A8 | 通过 | `g0-facts.md` 存在 3563 bytes；sha256 `3d86fd8a4a51...`；后两张卡明确标缺证据 |
| A9 | 通过 | POST/PUT/PATCH 全 404；forms=0、submits=0；state 前后 SHA256 一致 |
| A10 | 通过 | 适配层返回 `SNAPSHOT_STATE_MISSING` / `SNAPSHOT_STATE_INVALID`；面板 500 注入显示“真实状态读不出来”，无假卡片 |
| A11 | 通过 | 390×844 无横向溢出；点卡片 `detailOpen=true`，详情全屏；`GULI-P1-detail-390.png` |
| A12 | 通过 | 点击到 iframe 可交互 293 / 343 / 416 ms，中位数 343 ms |
| A13 | 通过 | 插件运行后 state mtime 仍为 06:19:47，rooms=2、bots=10、revision=1064；`state.lock` 由桌面 DSH PID 48344 持有，插件未 claim |
| A14 | 通过（适配层） | 独立 fixture 1 项目/1 卡/0 证据/2-8 闸门；包内 6 个 `0.3.10-guli.1` host 文件哈希全部一致 |

范围说明：

1. **A2** 的 `DS Bot` 只出现在 DSH 外层工作区列表，来自现有状态数据；插件页本身没有旧品牌。P1.0 不改 DSH 工作区名，否则就是写状态。
2. **A10** 的错误态由“适配层真实负例 + 面板 500 注入”组成，没有删除或破坏真实 `state.json`。
3. **A14** 当前只激活 Guli 只读 host；原版 `index.js` 和 `0.3.10-guli.1` 团队运行时保留在包内，完整运行时复验放到 P1.1，不能把 P1.0 说成“团队能力已接回”。

已补的回滚演练：把 `guli-bot` 从 profile 的 bundles 与 `node_modules` 移出后启动 Web，侧栏不再出现 `Guli Bot`；恢复后 API 200、revision 1064、入口回归。证据见 `dsh-web-rollback.png`。

验收证据路径：

```text
D:/guli/projects/guli-bot/build/dsh-web-guli.png
D:/guli/projects/guli-bot/build/dsh-web-error.png
D:/guli/projects/guli-bot/build/dsh-web-rollback.png
D:/guli/projects/guli-bot/build/GULI-P1-live-1600.png
D:/guli/projects/guli-bot/build/GULI-P1-live-390.png
D:/guli/projects/guli-bot/build/GULI-P1-detail-390.png
D:/guli/projects/guli-bot/build/check-dsh-panel.cjs
D:/guli/projects/guli-bot/build/check-mobile-detail.cjs
D:/guli/projects/guli-bot/build/check-snapshot-errors.mjs
```

