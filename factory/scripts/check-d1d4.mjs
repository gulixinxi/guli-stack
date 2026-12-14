#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = 'D:\\guli\\projects\\guli-factory';
const LIB = path.join(ROOT, 'docs', 'projects', 'LIBRETAIL');
const OPS = path.join(ROOT, 'docs', 'projects', 'DSH-OPS');
const JSONF = path.join(LIB, 'D1-D4-CONFIRMATION.json');
const MDF = path.join(LIB, 'D1-D4-CONFIRMATION.md');
const PRD = path.join(LIB, 'PRD-PILOT-01.md');
const STEP8 = path.join(OPS, 'STEP-08-ACCEPTANCE.json');
const RESOLVED = path.join(LIB, 'STEP08-RESOLVED.json');
const DECLOG = 'C:\\Users\\Administrator\\Doubao\\chats\\2026-11-24\\new-chat-1\\DECISION_LOG.md';
const PLAN = path.join(OPS, 'PLAN-DSH-OPS-01.md');

const checks = [];
const check = (id, ok, detail='') => checks.push({id, ok:Boolean(ok), detail});
const read = (p) => fs.readFileSync(p, 'utf8').replace(/^\uFEFF/, '').replace(/\r\n/g, '\n');
const sha = (buf) => crypto.createHash('sha256').update(buf).digest('hex').toUpperCase();
for (const p of [JSONF, MDF, PRD, STEP8, RESOLVED, DECLOG, PLAN]) check(`exists:${path.basename(p)}`, fs.existsSync(p), p);

const d = JSON.parse(read(JSONF));
const md = read(MDF);
const dec = read(DECLOG);
const plan = read(PLAN);
const prdBuf = fs.readFileSync(PRD);
check('record_id', d.record_id === 'D1-D4-CONFIRMATION-20261127', d.record_id);
check('record_status', d.status === 'OWNER_CONFIRMED_WITH_PENDING_IMPLEMENTATION', d.status);
check('decided_by_owner', d.decidedBy === 'Owner' && d.decidedAt === '2026-11-27T06:37:06+08:00', `${d.decidedBy}/${d.decidedAt}`);
check('four_items', (d.decisions || []).length === 4 && ['D1','D2','D3','D4'].every((x) => d.decisions.some((y) => y.id === x)), 'items');
const g = (id) => d.decisions.find((x) => x.id === id) || {};
check('d1_decided_no_transfer', g('D1').status === 'DECIDED' && g('D1').choice === 'NO_TRANSFER' && g('D1').decision.includes('不允许互调'), JSON.stringify(g('D1').choice));
check('d4_decided_same_entity', g('D4').status === 'DECIDED' && g('D4').choice === 'SAME_BILLING_ENTITY' && g('D4').decision.includes('同一开票主体'), JSON.stringify(g('D4').choice));
check('d2_direction_only', g('D2').status === 'DIRECTION_DECIDED_IMPLEMENTATION_PENDING' && g('D2').carried_from.includes('DEC-047') && g('D2').decision.includes('预留'), g('D2').status);
check('d3_direction_only', g('D3').status === 'DIRECTION_DECIDED_SOURCE_PENDING' && g('D3').carried_from.includes('DEC-047') && g('D3').decision.includes('不承诺'), g('D3').status);
check('next_actions_d1', (g('D1').next_actions || []).length >= 4, String((g('D1').next_actions || []).length));
check('next_actions_d4', (g('D4').next_actions || []).length >= 4, String((g('D4').next_actions || []).length));
check('next_actions_d2', (g('D2').next_actions || []).length >= 6, String((g('D2').next_actions || []).length));
check('next_actions_d3', (g('D3').next_actions || []).length >= 5, String((g('D3').next_actions || []).length));
check('md_has_d1', md.includes('D1：不允许互调') && md.includes('LIB_BATCH'), 'D1 section');
check('md_has_d4', md.includes('D4：同一开票主体') && md.includes('同一税号'), 'D4 section');
check('md_marks_d2d3_pending', md.includes('方向已定') && md.includes('落地待办') && md.includes('来源待办'), 'pending labels');
check('dec048_present', dec.includes('DEC-048 D1/D4 Owner 口径确认'), 'missing DEC-048');
check('dec048_choices', dec.includes('D1 = 不允许互调') && dec.includes('D4 = 同一开票主体'), 'choices missing');
check('prd_body_still_D362', prdBuf.subarray(0, 10191).length === 10191 && sha(prdBuf.subarray(0, 10191)) === (d.prd_body_hash_at_step08 || ''), sha(prdBuf.subarray(0, 10191)));
const s8 = JSON.parse(read(STEP8));
check('step08_still_accepted', s8.status === 'STEP08_ACCEPTED' && s8.checks === 57 && s8.failed.length === 0, `${s8.status}/57`);
const res = JSON.parse(read(RESOLVED));
check('step08_counts_unchanged', res.final_counts?.accept === 23 && res.final_counts?.reject === 3, JSON.stringify(res.final_counts));
check('plan_review_note', plan.includes('D1/D4 Owner 口径确认') && plan.includes('DEC-048'), 'plan note missing');
check('plan_step10_note', /\| 10 \| \[ \] \| D1\/D4 已确认；D2\/D3 待落地 \|/.test(plan), 'step10 note');

const failed = checks.filter((x) => !x.ok);
const status = failed.length ? 'D1D4_FAILED' : 'D1D4_OWNER_CONFIRMED_PENDING_IMPLEMENTATION';
const result = {
  status,
  record_id: d.record_id,
  decidedAt: d.decidedAt,
  d1: g('D1').choice,
  d4: g('D4').choice,
  d2: g('D2').status,
  d3: g('D3').status,
  checks: checks.length,
  passed: checks.length - failed.length,
  failed,
  generated_at: new Date().toISOString(),
  evidence: { json: JSONF, md: MDF, prd: PRD, step08: STEP8, decision_log: DECLOG }
};
fs.writeFileSync(path.join(OPS, 'D1-D4-ACCEPTANCE.json'), JSON.stringify(result, null, 2) + '\n', 'utf8');
console.log(JSON.stringify(result, null, 2));
process.exit(failed.length ? 2 : 0);
