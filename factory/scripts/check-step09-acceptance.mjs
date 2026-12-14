#!/usr/bin/env node
// Step 09 机器验收：只读检查用量报告、Kill Switch、预检门与 Bot 未被改动。
import fs from 'node:fs';
import crypto from 'node:crypto';
import { spawnSync } from 'node:child_process';

const ROOT = 'D:/guli/projects/guli-factory';
const DOCS = `${ROOT}/docs/projects/DSH-OPS`;
const SCRIPTS = `${ROOT}/scripts`;
const STATE = 'C:/Users/Administrator/.dsh/bot/state.json';
const BOT_ID = 'session-899ec67e-995a-4ac5-a7d9-e234f76416d2';
const REPORT = `${DOCS}/gpt-usage-report-20261127.json`;
const SWITCH = `${DOCS}/gpt-kill-switch.json`;
const SIM89 = `${DOCS}/gpt-kill-switch.sim-89.json`;
const SIM2FAIL = `${DOCS}/gpt-kill-switch.sim-2fail.json`;
const checks = [];

function sha256(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex').toUpperCase();
}
function add(name, pass, detail) {
  checks.push({ name, pass: Boolean(pass), detail });
}
function json(file) {
  return JSON.parse(fs.readFileSync(file, 'utf8'));
}
function run(script, args) {
  return spawnSync(process.execPath, [script, ...args], { encoding: 'utf8' });
}

add('usage report exists', fs.existsSync(REPORT), REPORT);
const report = fs.existsSync(REPORT) ? json(REPORT) : {};
add('usage calls=3', report?.totals?.calls === 3, report?.totals?.calls);
add('usage failed=0', report?.totals?.failed === 0, report?.totals?.failed);
add('usage failure_rate=0', report?.totals?.failure_rate_pct === 0, report?.totals?.failure_rate_pct);
add('usage result ok', report?.result?.status === 'USAGE_REPORT_OK', report?.result?.status);
add('usage source hash matches', report?.source?.usage_sha256 === sha256(`${DOCS}/gpt-usage.jsonl`), report?.source?.usage_sha256);
add('quota source hash matches', report?.source?.quota_sha256 === sha256(`${DOCS}/gpt-quota-snapshot.json`), report?.source?.quota_sha256);
add('usage by_purpose has 3 purposes', Object.keys(report?.by_purpose || {}).length === 3, Object.keys(report?.by_purpose || {}).join(','));

add('kill switch exists', fs.existsSync(SWITCH), SWITCH);
const sw = fs.existsSync(SWITCH) ? json(SWITCH) : {};
add('kill switch armed', sw.status === 'ARMED', sw.status);
add('kill switch blocks=false', sw.block_new_requests === false, sw.block_new_requests);
add('kill switch stop threshold=90', sw?.inputs?.stop_new_requests_when_remaining_below_pct === 90, sw?.inputs?.stop_new_requests_when_remaining_below_pct);
add('kill switch hard stop=20', sw?.inputs?.hard_stop_when_remaining_below_pct === 20, sw?.inputs?.hard_stop_when_remaining_below_pct);

const sim89 = fs.existsSync(SIM89) ? json(SIM89) : {};
add('sim 89 exists', fs.existsSync(SIM89), SIM89);
add('sim 89 tripped', sim89.tripped === true, sim89.tripped);
add('sim 89 reason weekly budget', sim89.reason === 'WEEKLY_BUDGET_10_PCT_REACHED', sim89.reason);
const sim2 = fs.existsSync(SIM2FAIL) ? json(SIM2FAIL) : {};
add('sim 2 failures tripped', sim2.tripped === true, sim2.tripped);
add('sim 2 failures reason', sim2.reason === 'CONSECUTIVE_FAILURES_2', sim2.reason);

const actualGate = run(`${SCRIPTS}/gpt-preflight.mjs`, []);
add('preflight allows actual', actualGate.status === 0, `exit=${actualGate.status}`);
const simGate = run(`${SCRIPTS}/gpt-preflight.mjs`, [`--switch=${SIM89}`]);
add('preflight blocks sim 89', simGate.status === 1, `exit=${simGate.status}`);

add('state hash unchanged', sha256(STATE) === 'A3D590A01639BDAA0A6E79DF07DF6FD320FB243924AC0074AB414F3A88DDE1B7', sha256(STATE));
const state = json(STATE);
const bot = state?.bots?.[BOT_ID];
add('GPT bot still exists', Boolean(bot), bot?.name);
add('GPT bot name unchanged', bot?.name === '谷粒·GPT审稿', bot?.name);
add('GPT bot permission read-only', bot?.permission === 'read-only', bot?.permission);
add('no credential strings in step09 outputs', !/access_token|refresh_token|password|client_secret/i.test(
  [REPORT, SWITCH, SIM89, SIM2FAIL].filter((f) => fs.existsSync(f)).map((f) => fs.readFileSync(f, 'utf8')).join('\n')
), 'checked four step09 json files');

const failed = checks.filter((c) => !c.pass);
const result = {
  generated_at: new Date().toISOString(),
  status: failed.length ? 'STEP09_REJECTED' : 'STEP09_ACCEPTED',
  checks_total: checks.length,
  checks_passed: checks.length - failed.length,
  failed,
  checks,
  evidence: {
    report: REPORT,
    report_sha256: fs.existsSync(REPORT) ? sha256(REPORT) : null,
    switch: SWITCH,
    switch_sha256: fs.existsSync(SWITCH) ? sha256(SWITCH) : null,
    sim89: SIM89,
    sim89_sha256: fs.existsSync(SIM89) ? sha256(SIM89) : null,
    sim2fail: SIM2FAIL,
    sim2fail_sha256: fs.existsSync(SIM2FAIL) ? sha256(SIM2FAIL) : null,
    state: STATE,
    state_sha256: sha256(STATE),
  },
};
fs.writeFileSync(`${DOCS}/STEP-09-ACCEPTANCE.json`, `${JSON.stringify(result, null, 2)}\n`, 'utf8');
process.stdout.write(`${JSON.stringify({ status: result.status, checks_total: result.checks_total, checks_passed: result.checks_passed, failed: result.failed }, null, 2)}\n`);
process.exit(failed.length ? 1 : 0);
