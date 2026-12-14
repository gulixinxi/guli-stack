// Step 06 机器验收门：检查真实 Bot 会话、只读权限、预审产物、用量账本与额度快照。
import fs from 'node:fs';
import crypto from 'node:crypto';

const ROOT = 'D:/guli/projects/guli-factory/docs/projects/DSH-OPS';
const STATE = 'C:/Users/Administrator/.dsh/bot/state.json';
const CACHE = 'C:/Users/Administrator/.dsh/storages/session_projcache/sessions/session-899ec67e-995a-4ac5-a7d9-e234f76416d2.json';
const BOT_ID = 'session-899ec67e-995a-4ac5-a7d9-e234f76416d2';

const checks = [];
const add = (name, ok, detail) => checks.push({ name, ok, detail });

const state = JSON.parse(fs.readFileSync(STATE, 'utf8'));
const bot = state.bots[BOT_ID];
add('bot_exists', !!bot, BOT_ID);
add('bot_name', bot?.name === '谷粒·GPT审稿', bot?.name);
add('bot_model', bot?.model === 'openai-codex/gpt-6.2-sol', bot?.model);
add('bot_effort', bot?.effort === 'high', bot?.effort);
add('bot_read_only', bot?.permission === 'read-only', bot?.permission);
add('bot_no_capabilities', Array.isArray(bot?.capabilities) && bot.capabilities.length === 0, bot?.capabilities?.length);
add('bot_instructions_no_tools', (bot?.instructions || '').includes('不调用工具'), 'instructions');

const cache = JSON.parse(fs.readFileSync(CACHE, 'utf8'));
const rows = cache.record.rows;
add('session_preset_read_only', rows?.permissions?.val?.preset === 'read-only', rows?.permissions?.val?.preset);
add('session_sandbox_read_only', rows?.sandboxMode?.val === 'read-only', rows?.sandboxMode?.val);
add('session_turns_4', rows?.sessionStats?.val?.turns === 4, rows?.sessionStats?.val?.turns);
add('session_no_tool_ms', rows?.sessionStats?.val?.toolMs === 0, rows?.sessionStats?.val?.toolMs);
add('session_last_turn_4', rows?.tokenUsage?.val?.last?.turn === 4, rows?.tokenUsage?.val?.last?.turn);

const pre = JSON.parse(fs.readFileSync(`${ROOT}/gpt-pre-review.json`, 'utf8'));
const requiredTop = ['review_id', 'project_id', 'source_hash', 'model', 'sent_at', 'findings'];
const requiredFinding = ['finding_id', 'severity', 'sourceSection', 'evidence', 'question', 'acceptance'];
add('prereview_top_fields', requiredTop.every(k => pre[k] !== undefined), requiredTop.join(','));
add('prereview_source_hash', /^[a-f0-9]{64}$/.test(pre.source_hash), pre.source_hash);
add('prereview_findings_3', pre.findings?.length === 3, pre.findings?.length);
add('prereview_finding_fields', pre.findings?.every(f => requiredFinding.every(k => f[k])), 'six fields');
add('prereview_severity_enum', pre.findings?.every(f => ['blocker', 'major', 'minor'].includes(f.severity)), 'severity');

const usageLines = fs.readFileSync(`${ROOT}/gpt-usage.jsonl`, 'utf8').trim().split(/\r?\n/).map(JSON.parse);
const requiredUsage = ['ts', 'review_id', 'project_id', 'model', 'input_tokens', 'output_tokens', 'status', 'stop_reason'];
add('usage_records_3', usageLines.length === 3, usageLines.length);
add('usage_required_fields', usageLines.every(x => requiredUsage.every(k => x[k] !== undefined)), requiredUsage.join(','));
add('usage_all_ok', usageLines.every(x => x.status === 'ok' && x.stop_reason === 'complete'), 'status');

const quota = JSON.parse(fs.readFileSync(`${ROOT}/gpt-quota-snapshot.json`, 'utf8'));
add('quota_weekly_snapshot', quota.windows?.weekly?.remaining_pct === 100, quota.windows?.weekly?.remaining_pct);
add('quota_manual_cap_10', quota.budget_policy?.weekly_cap_pct === 10, quota.budget_policy?.weekly_cap_pct);
add('quota_status', quota.status === 'QUOTA_SNAPSHOT_OK_MANUAL_WEEKLY_CAP', quota.status);

for (const name of ['STEP-06-emptyrun-ok.png', 'STEP-06-permission-readonly.png', 'STEP-06-codex-quota.png', 'STEP-06-prereview-3findings.png']) {
  add(`evidence_${name}`, fs.existsSync(`${ROOT}/evidence/${name}`), name);
}

const failed = checks.filter(x => !x.ok);
console.log(JSON.stringify({ status: failed.length ? 'FAILED' : 'STEP06_ACCEPTED', checks: checks.length, failed, checks }, null, 2));
if (failed.length) process.exitCode = 2;
