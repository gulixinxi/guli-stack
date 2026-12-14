#!/usr/bin/env node
// Step 09：只读汇总 GPT 审稿用量，不读取正文、不改 Bot、不触发模型调用。
// 默认汇总全部记录；可用 --date=YYYY-MM-DD 或 --from/--to 过滤。
import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';

const ROOT = 'D:/guli/projects/guli-factory';
const USAGE_PATH = `${ROOT}/docs/projects/DSH-OPS/gpt-usage.jsonl`;
const QUOTA_PATH = `${ROOT}/docs/projects/DSH-OPS/gpt-quota-snapshot.json`;
const args = process.argv.slice(2);

function arg(name, fallback = null) {
  const hit = args.find((v) => v.startsWith(`${name}=`));
  return hit ? hit.slice(name.length + 1) : fallback;
}

function sha256(file) {
  if (!fs.existsSync(file)) return null;
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex').toUpperCase();
}

function readJsonl(file) {
  if (!fs.existsSync(file)) throw new Error(`missing usage ledger: ${file}`);
  return fs.readFileSync(file, 'utf8')
    .split(/\r?\n/)
    .filter((line) => line.trim())
    .map((line, index) => {
      try {
        return JSON.parse(line);
      } catch (error) {
        throw new Error(`invalid JSONL at line ${index + 1}: ${error.message}`);
      }
    });
}

function withinPeriod(row, from, to) {
  const day = String(row.ts || '').slice(0, 10);
  if (!day) return false;
  if (from && day < from) return false;
  if (to && day > to) return false;
  return true;
}

function pct(part, total) {
  return total ? Number(((part / total) * 100).toFixed(1)) : 0;
}

const from = arg('--from');
const to = arg('--to') || arg('--date');
const out = arg('--out');
const rows = readJsonl(USAGE_PATH).filter((row) => withinPeriod(row, from, to));
const quota = JSON.parse(fs.readFileSync(QUOTA_PATH, 'utf8'));

const totals = {
  calls: rows.length,
  ok: 0,
  failed: 0,
  input_tokens: 0,
  uncached_input_tokens: 0,
  cache_read_tokens: 0,
  output_tokens: 0,
};
const byDate = {};
const byPurpose = {};
const failures = [];

for (const row of rows) {
  const ok = row.status === 'ok';
  const day = String(row.ts || '').slice(0, 10);
  const purpose = row.purpose || 'unknown';
  if (ok) totals.ok += 1; else totals.failed += 1;
  totals.input_tokens += Number(row.input_tokens || 0);
  totals.uncached_input_tokens += Number(row.uncached_input_tokens || 0);
  totals.cache_read_tokens += Number(row.cache_read_tokens || 0);
  totals.output_tokens += Number(row.output_tokens || 0);

  byDate[day] ??= { calls: 0, failed: 0, input_tokens: 0, output_tokens: 0 };
  byDate[day].calls += 1;
  if (!ok) byDate[day].failed += 1;
  byDate[day].input_tokens += Number(row.input_tokens || 0);
  byDate[day].output_tokens += Number(row.output_tokens || 0);

  byPurpose[purpose] ??= { calls: 0, failed: 0, input_tokens: 0, output_tokens: 0 };
  byPurpose[purpose].calls += 1;
  if (!ok) byPurpose[purpose].failed += 1;
  byPurpose[purpose].input_tokens += Number(row.input_tokens || 0);
  byPurpose[purpose].output_tokens += Number(row.output_tokens || 0);

  if (!ok) failures.push({ review_id: row.review_id, status: row.status, stop_reason: row.stop_reason });
}

const weeklyRemaining = Number(quota?.windows?.weekly?.remaining_pct);
const stopAt = Number(quota?.budget_policy?.stop_new_requests_when_weekly_remaining_below_pct);
const hardStopAt = Number(quota?.budget_policy?.hard_stop_when_remaining_below_pct);
let quotaStatus = 'OK';
if (Number.isFinite(weeklyRemaining) && Number.isFinite(hardStopAt) && weeklyRemaining <= hardStopAt) quotaStatus = 'HARD_STOP';
else if (Number.isFinite(weeklyRemaining) && Number.isFinite(stopAt) && weeklyRemaining <= stopAt) quotaStatus = 'STOP_NEW_REQUESTS';
else if (Number.isFinite(weeklyRemaining) && Number.isFinite(stopAt) && weeklyRemaining <= stopAt + 5) quotaStatus = 'NEAR_LIMIT';

const report = {
  generated_at: new Date().toISOString(),
  period: { from: from || 'all', to: to || 'all' },
  source: {
    usage: USAGE_PATH,
    usage_sha256: sha256(USAGE_PATH),
    quota: QUOTA_PATH,
    quota_sha256: sha256(QUOTA_PATH),
  },
  totals: {
    ...totals,
    failure_rate_pct: pct(totals.failed, totals.calls),
    avg_output_tokens_per_call: totals.calls ? Number((totals.output_tokens / totals.calls).toFixed(1)) : 0,
  },
  by_date: byDate,
  by_purpose: byPurpose,
  failures,
  quota: {
    observed_at: quota.observed_at,
    weekly_remaining_pct: weeklyRemaining,
    weekly_reset_at: quota?.windows?.weekly?.reset_at,
    stop_new_requests_when_remaining_below_pct: stopAt,
    hard_stop_when_remaining_below_pct: hardStopAt,
    status: quotaStatus,
  },
  result: {
    status: totals.failed > 0 ? 'FAILURES_PRESENT' : (quotaStatus === 'OK' || quotaStatus === 'NEAR_LIMIT' ? 'USAGE_REPORT_OK' : 'QUOTA_STOP'),
    note: '只读汇总，不记录正文；失败率按 status!="ok" 计算。',
  },
};

const text = `${JSON.stringify(report, null, 2)}\n`;
if (out) {
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, text, 'utf8');
}
process.stdout.write(text);
