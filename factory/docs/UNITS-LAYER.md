# 功能单元层：画布上那个节点是什么

一句话：**一个单元 = 一个能交付的东西**（一个模块、一个页面、一张定稿文档），
工单挂在单元下，单元状态由它名下的工单推出来，不手填。
没有这一层，画布只能画"单"，画不出"系统"。

## 命令

```powershell
cd D:\guli\projects\guli-factory

# 起草：只从「交付/功能/页面/范围/模块」这类小节的清单里取，不当章节标题用
python scripts\taskctl.py unit --project GULI-GEO --draft
python scripts\taskctl.py unit --project GULI-GEO --draft --write   # 确认后再落库

# 手工编：编号自己定（01 / 02A / 02B 都行），父级可留空
python scripts\taskctl.py unit --project GULI-BRIDGE --add 01 --name "业务模型与 UI 定稿（1.1.17）"

# 把历史单补挂上去（不用重建）
python scripts\taskctl.py unit --project GULI-BRIDGE --bind 01 --task GULI-BRIDGE-001 GULI-BRIDGE-002

# 看：每格状态 + 名下工单
python scripts\taskctl.py unit --project GULI-BRIDGE
```

新建单时挂单元：`create ... --unit 01`。单元不存在会被拒，不允许"现编"。

## 单元状态怎么来的

| 名下工单 | 单元显示 |
| --- | --- |
| 没有单 | 未开始 |
| 有 RUNNING / COMPLETED | 进行中 |
| 全 VERIFIED / OWNER_APPROVED | 已完成 |
| 有 FAILED 且没有在跑的 | 有问题 |

所以单元状态永远是工单的投影。想让格子变绿，只能让单过 verify，改不了文案。

## 和需求层的关系

- 需求层回答"哪一版需求被谁确认"（`prd_versions` / `prd_confirms`）
- 单元层回答"这一版需求拆成了哪几块、每块做到哪"
- 建单同时挂 `prd_version` + `prd_hash` + `unit_id`，事后能查"这单是按第几版需求的第几块做的"

## 现状（2026-12-13）

- 谷粒桥信息：1 个单元 `01 业务模型与 UI 定稿（1.1.17）`，8 单已回挂（1 验 / 3 跑 / 2 失败 / 2 待验收）
- 谷粒 GEO：草案 21 条（P0–P4 阶段任务），**未落库**——PRD 要重梳理，单元等需求定稿后再编
- 其余 13 个项目：还没有单元，工作台「功能单元」页会提示去 `--draft`