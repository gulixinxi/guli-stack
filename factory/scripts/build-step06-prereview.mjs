// Step 06：把一次真实 GPT 只读预审的回复固化为结构化记录。
// 本次输入是合成演练包，不含真实项目、客户或个人信息。
import fs from 'node:fs';
import crypto from 'node:crypto';

const REVIEW_ID = 'REH-2026-11-27-001';
const PROJECT_ID = 'DSH-OPS-DRYRUN';
const SESSION_ID = 'session-899ec67e-995a-4ac5-a7d9-e234f76416d2';
const OUT = 'D:/guli/projects/guli-factory/docs/projects/DSH-OPS/gpt-pre-review.json';

const packageText = [
  '审稿包 ID: REH-2026-11-27-001',
  '类型: 演练包（合成数据，不含真实项目、客户或个人信息）',
  '范围: 会员积分兑换优惠券的 PRD 片断',
  '需求: 用户可用积分兑换优惠券；每单限用一张；退款时优惠券退回；不可兑换现金。',
  '接口契约: POST /api/points/redeem，入参 userId、couponId；200 返回 orderId、status；409 积分不足；401 未登录。',
  '验收: 1) 积分不足返回 409 且不生成订单；2) 同一 couponId 并发重复提交只生成一个订单；3) 退款后券状态为 unused；4) 日志不得记录完整手机号。',
  '边界: 券过期、库存为 0、重复点击。',
].join('\n');

const findings = [
  {
    finding_id: 'REH-001',
    severity: 'major',
    rawSeverity: 'high',
    sourceSection: '接口契约',
    evidence: '请求接受 `userId`，但契约仅定义未登录返回 `401`，未规定登录身份与积分扣减账户如何绑定。',
    question: '兑换账户是否由登录态确定？若保留 `userId`，登录身份与 `userId` 不一致时返回什么？',
    acceptance: '未登录返回 `401`；已登录用户不能通过修改 `userId` 扣减他人积分或为他人生成兑换订单，且拒绝响应符合契约。',
  },
  {
    finding_id: 'REH-002',
    severity: 'major',
    rawSeverity: 'high',
    sourceSection: '接口契约 / 验收 / 边界',
    evidence: '“同一 couponId 并发重复提交只生成一个订单”未区分同一用户重试与不同用户兑换，也未定义过期或无库存时的响应和副作用。',
    question: '幂等键及其作用域是什么？重复请求、券过期和库存不足各返回什么？',
    acceptance: '同一兑换请求并发重试只生成一个订单、扣一次积分、减一次库存；不同用户的请求不被误去重；过期或无库存请求不生成订单、不加积分，响应符合契约。',
  },
  {
    finding_id: 'REH-003',
    severity: 'minor',
    rawSeverity: 'medium',
    sourceSection: '需求 / 验收 / 边界',
    evidence: '验收要求退款后券状态为 `unused`，但未说明部分退款、退款时券已过期或退款事件重复时的行为。',
    question: '哪种退款触发返券？已过期的券退回后是否仍可使用，原有有效期是否改变？',
    acceptance: '分别定义全额退款、部分退款、退款时券已过期的预期状态和可用性；重复处理同一退款事件不会重复返券，每种情形有独立验收用例。',
  },
];

const sourceHash = crypto.createHash('sha256').update(packageText, 'utf8').digest('hex');
const record = {
  review_id: REVIEW_ID,
  project_id: PROJECT_ID,
  source_hash: sourceHash,
  source_hash_scope: 'review package body only',
  sent_at: '2026-11-27T03:37:40+08:00',
  model: 'openai-codex/gpt-6.2-sol',
  bot: '谷粒·GPT审稿',
  session_id: SESSION_ID,
  permission_preset: 'read-only',
  mode: 'synthetic-dry-run',
  status: 'candidate-only',
  input_note: '首轮发送时命令补全前缀 /permission 被带入消息开头；模型仍按审稿包正文处理。本记录按正文计算 source_hash，前缀作为发送工件单独记录。',
  prompt_prefix_artifact: '/permission',
  findings,
};
fs.writeFileSync(OUT, JSON.stringify(record, null, 2) + '\n', 'utf8');
console.log(JSON.stringify({ out: OUT, source_hash: sourceHash, findings: findings.length }, null, 2));
