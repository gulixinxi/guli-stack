#!/usr/bin/env node
// Step 09：额度 Kill Switch 判定器。只写本地开关文件，不改 Bot、不删凭据、不调用模型。
// 实际停用仍需在 DSH UI 停用「谷粒·GPT审稿」；本脚本负责“是否允许发新请求”的硬判定。
import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';

const ROOT = 'D:/guli/projects/guli-factory';
const USAGE_PATH = `${ROOT}/docs/projects/DSH-OPS/gpt-usage.jsonl`;
const QUOTA_PATH = `${ROOT}/docs/projects/DSH-OPS/gpt-quota-snapshot.json`;
const DEFAULT_OUT = `${ROOT}/docs/projects/DSH-OPS/gpt-kill-switch.json`;
const args = process.argv.slice(2);

function arg(name, fallback = null) {
  const hit = args.find((v) => v.startsWith(`${name}=`));
  return hit ? hit.slice(name.length + 1) : fallback;
}

function numArg(name) {
  const value = arg(name);
  if (value === null) return null;
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) throw new Error(`${name} must be a number`);
  return parsed;
}

function sha256(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex').toUpperCase();
}

function readJsonl(file) {
  return fs.readFileSync(file, 'utf8')
    .split(/\r?\n/)
    .filter((line) => line.trim())
    .map((line) => JSON.parse(line));
}

const rows = readJsonl(USAGE_PATH);
const quota = JSON.parse(fs.readFileSync(QUOTA_PATH, 'utf8'));
const weeklyRemaining = numArg('--simulate-weekly-remaining')
  ?? Number(quota?.windows?.weekly?.remaining_pct);
const stopAt = Number(quota?.budget_policy?.stop_new_requests_when_weekly_remaining_below_pct);
const hardStopAt = Number(quota?.budget_policy?.hard_stop_when_remaining_below_pct);

const simulatedFailures = numArg('--simulate-consecutive-failures');
let consecutiveFailures = 0;
if (simulatedFailures !== null) {
  consecutiveFailures = simulatedFailures;
} else {
  for (let i = rows.length - 1; i >= 0; i -= 1) {
    if (rows[i].status === 'ok') break;
    consecutiveFailures += 1;
  }
}

const quotaErrorRows = rows.filter((row) => {
  const text = `${row.status || ''} ${row.stop_reason || ''}`.toLowerCase();
  return /429|local_agent_quota|quota_exceeded|quota exceeded/.test(text);
});

let tripped = false;
let reason = 'NONE';
if (Number.isFinite(weeklyRemaining) && weeklyRemaining <= hardStopAt) {
  tripped = true;
  reason = 'HARD_STOP_20_PCT';
} else if (Number.isFinite(weeklyRemaining) && weeklyRemaining <= stopAt) {
  tripped = true;
  reason = 'WEEKLY_BUDGET_10_PCT_REACHED';
} else if (quotaErrorRows.length > 0) {
  tripped = true;
  reason = 'QUOTA_ERROR_OBSERVED';
} else if (consecutiveFailures >= 2) {
  tripped = true;
  reason = 'CONSECUTIVE_FAILURES_2';
}

const out = arg('--out', DEFAULT_OUT);
const switchState = {
  evaluated_at: new Date().toISOString(),
  status: tripped ? 'TRIPPED' : 'ARMED',
  tripped,
  reason,
  block_new_requests: tripped,
  inputs: {
    weekly_remaining_pct: weeklyRemaining,
    stop_new_requests_when_remaining_below_pct: stopAt,
    hard_stop_when_remaining_below_pct: hardStopAt,
    consecutive_failures: consecutiveFailures,
    quota_error_rows: quotaErrorRows.map((row) => row.review_id),
    simulated: simulatedFailures !== null || arg('--simulate-weekly-remaining') !== null,
  },
  source: {
    usage_sha256: sha256(USAGE_PATH),
    quota_sha256: sha256(QUOTA_PATH),
  },
  action: tripped
    ? 'BLOCK_NEW_REQUESTS; 在 DSH UI 停用「谷粒·GPT审稿」；保留凭据与历史记录。'
    : 'ALLOW_NEW_REQUESTS_WITHIN_MANUAL_10_PCT_BUDGET; 每次调用后重新判定。',
  release_condition: '额度已重置 + Owner 确认 + 先发一次最小空跑；三项缺一不可。',
  note: '本文件不是平台级额度限制；平台没有按应用设 10% 的原生入口。',
};

fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, `${JSON.stringify(switchState, null, 2)}\n`, 'utf8');
process.stdout.write(`${JSON.stringify(switchState, null, 2)}\n`);
