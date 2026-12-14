# 样例计划：GATE-002

> 仅用于 Step 02 数据契约样例，不是实际迁移演练计划。

## 目标

验证迁移演练闸门：只在 staging 写临时库，不碰生产；未获批准不执行。

## 交付契约

- 产出：迁移演练记录 + 回滚步骤。
- 证据：演练命令输出、临时库对账结果、回滚步骤路径。
- 验收：生产库未被写入；临时库可回滚；演练记录可追溯。

## 依赖与并行

- 依赖：GATE 项目合同已确认；staging 可访问。
- 并行组：无。
- 不依赖其他任务。

## 闸门

- 权重：heavy。
- 必走：Critical → Fetch → Thinking → Execution → Review → MetaReview → Verification → Evolution。
- 人工批准：进入 Execution 前必须由 Owner 批准。
