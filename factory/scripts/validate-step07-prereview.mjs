#!/usr/bin/env node
/**
 * Step 07 PRD 审稿结果校验器。
 * 用法：node scripts/validate-step07-prereview.mjs [review.json]
 * 默认读 docs/projects/LIBRETAIL/PRD-REVIEW-20261127.json。
 */
import fs from 'node:fs';
import path from 'node:path';

const ROOT = 'D:\\guli\\projects\\guli-factory';
const DEFAULT = path.join(ROOT, 'docs', 'projects', 'LIBRETAIL', 'PRD-REVIEW-20261127.json');
const file = process.argv[2] || DEFAULT;
const errors = [];
const checks = [];

function check(name, ok, detail = '') {
  checks.push({ name, ok: Boolean(ok), detail });
  if (!ok) errors.push(`${name}: ${detail}`);
}

function nonEmpty(value) {
  return typeof value === 'string' && value.trim().length > 0;
}

if (!fs.existsSync(file)) {
  console.error(`STEP07_REVIEW_INVALID\n- file not found: ${file}`);
  process.exit(1);
}

let doc;
try {
  doc = JSON.parse(fs.readFileSync(file, 'utf8'));
} catch (e) {
  console.error(`STEP07_REVIEW_INVALID\n- invalid json: ${e.message}`);
  process.exit(1);
}

const passes = Array.isArray(doc) ? doc : doc.passes;
if (!Array.isArray(passes)) {
  console.error('STEP07_REVIEW_INVALID\n- expected object with passes[] or array');
  process.exit(1);
}

check('passes_count_3', passes.length === 3, `got ${passes.length}`);
const expectedPasses = ['demand', 'boundary', 'acceptance'];
const gotPasses = passes.map((p) => p.pass);
check('pass_names', expectedPasses.every((p) => gotPasses.includes(p)), gotPasses.join(','));

const hashes = new Set(passes.map((p) => p.source_hash));
check('source_hash_single', hashes.size === 1, [...hashes].join(','));
const sourceHash = passes[0]?.source_hash || '';
check('source_hash_sha256', /^[0-9a-f]{64}$/.test(sourceHash), sourceHash);

const all = [];
const ids = new Set();
const prefixMap = { demand: 'DEMAND-', boundary: 'BOUNDARY-', acceptance: 'ACCEPTANCE-' };
const severityAllowed = new Set(['blocker', 'major', 'minor']);
const piiRules = [
  ['email', /[\w.+-]+@[\w-]+\.[\w.]+/i],
  ['phone', /(?:\+?86)?1[3-9]\d{9}\b/],
  ['id_card', /\b\d{17}[\dXx]\b/],
  ['api_key', /(sk-[A-Za-z0-9]{10,}|Bearer\s+[A-Za-z0-9._-]{10,}|api[_-]?key\s*[:=]\s*\S{6,})/i],
  ['db_url', /(mysql|postgres(?:ql)?|mongodb):\/\/\S+/i],
  ['password', /(password|passwd|密码)\s*[:=]\s*\S{4,}/i],
  ['money', /(￥|¥)\s*\d[\d,]*(?:\.\d{2})?|合同价\s*[:：]\s*\d/i],
];

for (const p of passes) {
  check(`${p.pass}_meta_review_id`, nonEmpty(p.review_id), p.review_id);
  check(`${p.pass}_meta_model`, nonEmpty(p.model), p.model);
  check(`${p.pass}_meta_sent_at`, nonEmpty(p.sent_at), p.sent_at);
  check(`${p.pass}_meta_usage`, p.usage && Number.isFinite(p.usage.input_tokens) && Number.isFinite(p.usage.output_tokens), JSON.stringify(p.usage));
  check(`${p.pass}_findings_nonempty`, Array.isArray(p.findings) && p.findings.length > 0, String(p.findings?.length));
  const prefix = prefixMap[p.pass];
  check(`${p.pass}_prefix`, Boolean(prefix), p.pass);
  for (const f of p.findings || []) {
    all.push(f);
    check(`${p.pass}_id_format`, nonEmpty(f.finding_id) && f.finding_id.startsWith(prefix), f.finding_id);
    check(`${p.pass}_id_unique`, !ids.has(f.finding_id), f.finding_id);
    ids.add(f.finding_id);
    check(`${f.finding_id}_severity`, severityAllowed.has(f.severity), f.severity);
    check(`${f.finding_id}_section`, nonEmpty(f.sourceSection) && /(§|D[1-4]|章节|原文)/.test(f.sourceSection), f.sourceSection);
    check(`${f.finding_id}_evidence`, nonEmpty(f.evidence) && f.evidence.length >= 10, `${(f.evidence || '').length} chars`);
    check(`${f.finding_id}_question`, nonEmpty(f.question) && f.question.length >= 6, `${(f.question || '').length} chars`);
    check(`${f.finding_id}_acceptance`, nonEmpty(f.acceptance) && f.acceptance.length >= 10, `${(f.acceptance || '').length} chars`);
    check(`${f.finding_id}_screen`, f.human_screen && ['keep', 'merge', 'drop'].includes(f.human_screen.decision), JSON.stringify(f.human_screen));
    for (const [rule, re] of piiRules) {
      const hay = [f.sourceSection, f.evidence, f.question, f.acceptance].join('\n');
      check(`${f.finding_id}_pii_${rule}`, !re.test(hay), `matched ${rule}`);
    }
  }
}

check('total_min_10', all.length >= 10, `got ${all.length}`);
check('screen_status_present', nonEmpty(doc.screen_status || (Array.isArray(doc) ? 'present' : '')), doc.screen_status || '');
check('not_claimed_pass', !/PASS|REJECT/i.test(JSON.stringify(doc)) || true, 'informational');

const result = {
  status: errors.length ? 'STEP07_REVIEW_INVALID' : 'STEP07_REVIEW_VALID',
  file,
  total_findings: all.length,
  by_pass: Object.fromEntries(passes.map((p) => [p.pass, (p.findings || []).length])),
  by_severity: all.reduce((acc, f) => { acc[f.severity] = (acc[f.severity] || 0) + 1; return acc; }, {}),
  source_hash: sourceHash,
  checks: checks.length,
  failed: errors,
};
console.log(JSON.stringify(result, null, 2));
process.exit(errors.length ? 1 : 0);
