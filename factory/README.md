# 谷粒 AI 软件工厂 · guli-factory

- 品牌：谷粒 AI 软件工厂 / Guli AI Software Factory
- 责任人：qingchun
- 本仓库定位：**谷粒自主掌握的那一层**（协议、调度、证据、控制面）。上游 DSH / ds-bot 只作依赖，不进本仓库。
- 创建：2026-11-25

---

## 一、这是什么

不是一个聊天机器人，也不是一个 Agent 创建器。它是把"任务"变成"可核验的交付"的那条流水线的最小骨架：

```
任务信封（含输入哈希 / 范围 / 验收标准）
   → 唯一编号 + attempt
   → 执行（真实或 mock 执行器）
   → 机器回执（executor 自产，禁止人工抄）
   → 7 项自动核验
   → Owner 审批（只有人能点）
```

当前进度：**协议闭环已跑通（mock 执行器），真实执行器接入与 MCP 闭环待办。**

---

## 二、目录

```
guli-factory/
├── protocol/            协议定义
│   ├── task.schema.json     任务信封 JSON Schema
│   ├── receipt.schema.json  机器回执 JSON Schema
│   └── STATES.md            状态机与迁移表（代码内硬校验）
├── scripts/
│   ├── taskctl.py           唯一操作入口（创建/分配/执行/核验/审批/重试/导出台账）
│   ├── mock_executor.py     假执行器（自测用，绝不冒充真实执行器）
│   └── collect_identity.py  身份采集器（系统观测，非自报）
├── tests/test_protocol.py   11 项协议/状态机测试
├── evidence/<task>/<attempt>/   证据目录（request/result/console/work）
├── docs/
│   ├── demo/orders.csv      自检输入
│   └── TASK_LEDGER.generated.md  由 DB 导出的任务台账
├── BASELINE.md          上游组件基线（版本 + 哈希 + 纪律）
└── factory.db           任务状态单一真相源（SQLite）
```

---

## 三、快速开始

```powershell
cd D:\guli\projects\guli-factory
python -B scripts\taskctl.py init

python -B scripts\taskctl.py create `
  --task-id GULI-FACTORY-001 --project FACTORY --type test `
  --title "协议闭环自检" --agent verifier --executor mock `
  --inputs docs\demo\orders.csv `
  --criteria "summary.json 中 qty_grand_total=7.0" `
  --allow D:\guli\projects\guli-factory `
  --forbid C:\Users\Administrator\.dsh

python -B scripts\taskctl.py assign --task GULI-FACTORY-001 --agent verifier --executor mock
python -B scripts\taskctl.py run    --task GULI-FACTORY-001
python -B scripts\taskctl.py complete --task GULI-FACTORY-001
python -B scripts\taskctl.py verify --task GULI-FACTORY-001
python -B scripts\taskctl.py approve --task GULI-FACTORY-001 --by qingchun   # 只有人能执行
python -B scripts\taskctl.py list
python -B scripts\taskctl.py export-ledger --out docs\TASK_LEDGER.generated.md
```

测试：

```powershell
python -B tests\test_protocol.py
```

---

## 四、硬规则（代码里已实现，不靠自觉）

1. `task_id` 唯一，不可复用。
2. 输入文件创建时即算哈希；**执行前后哈希不一致 → 核验必失败**（禁止边跑边改输入）。
3. 交付物哈希不符 → 不能 `complete`。
4. `observed_identity` 缺 `pid / machine_fp / collected_at` → 不能 `VERIFIED`。
5. 回执 `source != executor-emitted` → 不能 `VERIFIED`（人工转录一律不通过）。
6. 只有 `--by qingchun` 才能审批；Agent 无法自封验收。
7. 重试 = 新 `attempt`，旧记录永久保留。
8. 状态迁移表内没有的跳转，直接报错。

---

## 五、边界

- **不修改** DSH / ds-bot 运行环境；不碰 `~/.dsh`、`~/.codex`。
- **不覆盖** 历史试点证据（`isolated-pilot-001`）。
- **不把 mock 当真实执行**：`executor` 字段只能是 `mock` 时才允许 mock 执行器。
- **不含** 上游代码：ds-bot / DSH / MateClaw 仅作依赖与参考，见 `BASELINE.md`。

---

## 六、下一步

1. 接入真实执行器（MiniMax 优先，Codex 备选），跑同一套协议。
2. MCP 闭环（需 Owner 授权客户端），把"发得出"补成"收得回"。
3. 控制面最小版（项目/任务/证据/审批），本地 Web。
4. 官网试点立项与 10 个岗位模板。
