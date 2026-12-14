#!/usr/bin/env node
/**
 * Step 07 机器验收门。
 * 用法：node scripts/check-step07-acceptance.mjs
 * 输出：docs/projects/DSH-OPS/STEP-07-ACCEPTANCE.json
 *
 * 说明：Step 07 需要人工筛选签字。未签字时只返回 REVIEW_READY，不返回 ACCEPTED。
 */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = 'D:\\guli\\projects\\guli-factory';
const OUT_DIR = path.join(ROOT, 'docs', 'projects', 'DSH-OPS');
const LIB_DIR = path.join(ROOT, 'docs', 'projects', 'LIBRETAIL');
const REVIEW = path.join(LIB_DIR, 'PRD-REVIEW-20261127.json');
const REVIEW_MD = path.join(LIB_DIR, 'PRD-REVIEW-20261127.md');
const RAW_MD = path.join(LIB_DIR, 'PRD-REVIEW-20261127.raw.md');
const PRD = path.join(LIB_DIR, 'PRD-PILOT-01.md');
const PROMPT = path.join(OUT_DIR, 'PRD-REVIEW-PROMPT.md');
const BUILDER = path.join(ROOT, 'scripts', 'build-prd-packet.mjs');
const BUILDER2 = path.join(ROOT, 'scripts', 'build-step07-review.py');
const SIDE = 'C:\\Users\\Administrator\\.dsh\\bot\\side\\session-899ec67e-995a-4ac5-a7d9-e234f76416d2.json';
const PACKETS = ['demand', 'boundary', 'acceptance'].map((p) => path.join(LIB_DIR, 'packets', `PRD-LIBRETAIL-PILOT-01-${p}.md`));

const checks = [];
function check(id, ok, detail = '') {
  checks.push({ id, ok: Boolean(ok), detail });
}
function exists(p) { return fs.existsSync(p) && fs.statSync(p).size > 0; }
function sha256(text) { return crypto.createHash('sha256').update(text, 'utf8').digest('hex'); }
function read(p) { return fs.readFileSync(p, 'utf8'); }

for (const p of [REVIEW, REVIEW_MD, RAW_MD, PRD, PROMPT, BUILDER, BUILDER2, SIDE, ...PACKETS]) {
  check(`exists:${path.basename(p)}`, exists(p), p);
}

let review = {};
try { review = JSON.parse(read(REVIEW)); } catch { review = {}; }
const passes = review.passes || [];
const findings = passes.flatMap((p) => p.findings || []);
const sourceHash = review.source_hash || '';

check('review_id', review.review_id === 'PRD-LIBRETAIL-PILOT-01-REVIEW-20261127', review.review_id);
check('project_id', review.project_id === 'LIBRETAIL', review.project_id);
check('source_hash_sha256', /^[0-9a-f]{64}$/.test(sourceHash), sourceHash);
check('passes_3', passes.length === 3, String(passes.length));
check('pass_names', ['demand', 'boundary', 'acceptance'].every((p) => passes.some((x) => x.pass === p)), passes.map((p) => p.pass).join(','));
check('findings_total_26', findings.length === 26, String(findings.length));
check('findings_min_10', findings.length >= 10, String(findings.length));
check('by_pass_7_10_9', JSON.stringify(review.counts?.by_pass) === JSON.stringify({ demand: 7, boundary: 10, acceptance: 9 }), JSON.stringify(review.counts?.by_pass));
check('severity_split', review.counts?.by_severity?.major === 17 && review.counts?.by_severity?.minor === 9, JSON.stringify(review.counts?.by_severity));

const ids = new Set();
let fieldsOk = true;
let piiOk = true;
const pii = [
  /[\w.+-]+@[\w-]+\.[\w.]+/i,
  /(?:\+?86)?1[3-9]\d{9}\b/,
  /\b\d{17}[\dXx]\b/,
  /(sk-[A-Za-z0-9]{10,}|Bearer\s+[A-Za-z0-9._-]{10,}|api[_-]?key\s*[:=]\s*\S{6,})/i,
  /(mysql|postgres(?:ql)?|mongodb):\/\/\S+/i,
  /(password|passwd|密码)\s*[:=]\s*\S{4,}/i,
  /(￥|¥)\s*\d[\d,]*(?:\.\d{2})?|合同价\s*[:：]\s*\d/i,
];
for (const f of findings) {
  if (ids.has(f.finding_id)) fieldsOk = false;
  ids.add(f.finding_id);
  if (!f.finding_id || !f.severity || !f.sourceSection || !f.evidence || !f.question || !f.acceptance) fieldsOk = false;
  if (!['blocker', 'major', 'minor'].includes(f.severity)) fieldsOk = false;
  if (!f.human_screen || !['keep', 'merge', 'drop'].includes(f.human_screen.decision)) fieldsOk = false;
  if (pii.some((re) => re.test([f.sourceSection, f.evidence, f.question, f.acceptance].join('\n')))) piiOk = false;
}
check('finding_fields_complete', fieldsOk, 'missing or invalid field');
check('finding_ids_unique', ids.size === findings.length, `${ids.size}/${findings.length}`);
check('pii_zero', piiOk, 'forbidden PII pattern in finding fields');

const rawMd = exists(RAW_MD) ? read(RAW_MD) : '';
check('raw_has_three_pass_headings', ['需求审讯', '边界与异常', '验收标准'].every((x) => rawMd.includes(x)), 'missing heading');
check('raw_has_all_ids', findings.every((f) => rawMd.includes(`finding_id: ${f.finding_id}`)), 'raw missing finding id');

const reviewMd = exists(REVIEW_MD) ? read(REVIEW_MD) : '';
const rows = (reviewMd.match(/^\| (?:DEMAND|BOUNDARY|ACCEPTANCE)-\d{3} \|/gm) || []).length;
check('md_table_26_rows', rows === 26, String(rows));
check('md_has_screen_status', reviewMd.includes('PROPOSED_BY_ASSISTANT_PENDING_HUMAN') || reviewMd.includes('HUMAN_CONFIRMED'), 'screen status missing');
check('md_not_pass_claim', !/结论[:：]\s*PASS/i.test(reviewMd), 'claims PASS');

let sideJson = {};
try { sideJson = JSON.parse(read(SIDE)); } catch { sideJson = {}; }
const entries = sideJson[0]?.entries || [];
let rawHashesOk = true;
for (const p of passes) {
  const e = entries.find((x) => x.id === p.session?.side_entry_id);
  if (!e || sha256(e.answer) !== p.raw_answer_sha256) rawHashesOk = false;
  if (!p.usage || !(p.usage.input_tokens > 0) || !(p.usage.output_tokens > 0)) rawHashesOk = false;
}
check('raw_and_usage_linked', rawHashesOk, 'side entry hash or usage missing');
check('usage_increases', passes[0]?.usage?.input_tokens < passes[1]?.usage?.input_tokens && passes[1]?.usage?.input_tokens < passes[2]?.usage?.input_tokens, JSON.stringify(passes.map((p) => p.usage?.input_tokens)));
check('isolation_limitation_recorded', (review.notes || []).some((n) => n.includes('不满足') && n.includes('独立会话')), 'isolation note missing');
check('isolation_limitation_user_accepted', review.isolation_limitation_decision?.status === 'ACCEPTED_BY_USER', JSON.stringify(review.isolation_limitation_decision));

const packetHashes = [];
for (const p of PACKETS) {
  const m = exists(p) ? read(p).match(/source_hash:\s*([0-9a-f]{64})/) : null;
  packetHashes.push(m ? m[1] : null);
}
check('packet_hash_match_review', packetHashes.every((h) => h === sourceHash), JSON.stringify(packetHashes));

const screenConfirmed = review.screen_status === 'HUMAN_CONFIRMED';
check('human_screen_status', review.screen_status === 'PROPOSED_BY_ASSISTANT_PENDING_HUMAN' || screenConfirmed, review.screen_status);
check('screen_decision_matches', review.screen_decision?.status === review.screen_status, JSON.stringify(review.screen_decision));

const status = screenConfirmed ? 'STEP07_ACCEPTED' : 'STEP07_REVIEW_READY_PENDING_HUMAN';
const failed = checks.filter((c) => !c.ok);
const result = {
  status,
  review_id: review.review_id,
  source_hash: sourceHash,
  counts: { findings: findings.length, passes: passes.length, groups: review.counts?.unique_groups_proposed, by_severity: review.counts?.by_severity },
  screen_status: review.screen_status,
  checks: checks.length,
  passed: checks.length - failed.length,
  failed,
  generated_at: new Date().toISOString(),
  evidence: {
    review_json: REVIEW,
    review_md: REVIEW_MD,
    raw_md: RAW_MD,
    side_record: SIDE,
    packets: PACKETS,
  },
};
fs.mkdirSync(OUT_DIR, { recursive: true });
fs.writeFileSync(path.join(OUT_DIR, 'STEP-07-ACCEPTANCE.json'), JSON.stringify(result, null, 2) + '\n', 'utf8');
console.log(JSON.stringify(result, null, 2));
process.exit(status === 'STEP07_ACCEPTED' ? 0 : 2);
