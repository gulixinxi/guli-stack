# GPT 预审原始回复

- review_id：`REH-2026-11-27-001`
- bot：`谷粒·GPT审稿`
- model：`openai-codex/gpt-6.2-sol`
- permission：`read-only`
- sent_at：2026-11-27 03:37（Asia/Shanghai）
- 输入：合成演练包，不含真实项目、客户或个人信息
- 发送工件：消息开头带命令补全前缀 `/permission`；模型仍按审稿包正文处理。结构化记录按正文计算 `source_hash`，前缀单独标注。

## 原始输出

finding_id: REH-001 severity: high sourceSection: 接口契约 evidence: 请求接受 `userId`，但契约仅定义未登录返回 `401`，未规定登录身份与积分扣减账户如何绑定。 question: 兑换账户是否由登录态确定？若保留 `userId`，登录身份与 `userId` 不一致时返回什么？ acceptance: 未登录返回 `401`；已登录用户不能通过修改 `userId` 扣减他人积分或为他人生成兑换订单，且拒绝响应符合契约。

finding_id: REH-002 severity: high sourceSection: 接口契约 / 验收 / 边界 evidence: “同一 couponId 并发重复提交只生成一个订单”未区分同一用户重试与不同用户兑换，也未定义过期或无库存时的响应和副作用。 question: 幂等键及其作用域是什么？重复请求、券过期和库存不足各返回什么？ acceptance: 同一兑换请求并发重试只生成一个订单、扣一次积分、减一次库存；不同用户的请求不被误去重；过期或无库存请求不生成订单、不加积分，响应符合契约。

finding_id: REH-003 severity: medium sourceSection: 需求 / 验收 / 边界 evidence: 验收要求退款后券状态为 `unused`，但未说明部分退款、退款时券已过期或退款事件重复时的行为。 question: 哪种退款触发返券？已过期的券退回后是否仍可使用，原有有效期是否改变？ acceptance: 分别定义全额退款、部分退款、退款时券已过期的预期状态和可用性；重复处理同一退款事件不会重复返券，每种情形有独立验收用例。
