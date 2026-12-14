#!/usr/bin/env node
/**
 * Step 08 机器验收门。
 * 用法：node scripts/check-step08-acceptance.mjs
 * 输出：docs/projects/DSH-OPS/STEP-08-ACCEPTANCE.json
 */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = 'D:\\guli\\projects\\guli-factory';
const OUT_DIR = path.join(ROOT, 'docs', 'projects', 'DSH-OPS');
const LIB = path.join(ROOT, 'docs', 'projects', 'LIBRETAIL');
const PLAN = path.join(OUT_DIR, 'PLAN-DSH-OPS-01.md');
const DECLOG = 'C:\\Users\\Administrator\\Doubao\\chats\\2026-11-24\\new-chat-1\\DECISION_LOG.md';
const LEDGER = 'C:\\Users\\Administrator\\.dsh\\bot\\ledger\\group-session-668cef35-cde8-4d65-b64f-641ed8f3090b.jsonl';
const FILES = {
  merge: path.join(LIB, 'STEP08-MERGE.json'),
  mergeMd: path.join(LIB, 'STEP08-MERGE.md'),
  verify: path.join(LIB, 'STEP08-REVIEW-VERIFY.md'),
  arch: path.join(LIB, 'STEP08-REVIEW-ARCH.md'),
  archFull: path.join(LIB, 'STEP08-REVIEW-ARCH-FULL.md'),
  decisions: path.join(LIB, 'STEP08-OWNER-DECISIONS.json'),
  decisionsMd: path.join(LIB, 'STEP08-OWNER-DECISIONS.md'),
  resolved: path.join(LIB, 'STEP08-RESOLVED.json'),
  prd: path.join(LIB, 'PRD-PILOT-01.md'),
  plan: PLAN,
  declog: DECLOG,
  ledger: LEDGER,
};

const checks = [];
function check(id, ok, detail = '') { checks.push({ id, ok: Boolean(ok), detail }); }
function exists(p) { return fs.existsSync(p) && fs.statSync(p).size > 0; }
function read(p) { return fs.readFileSync(p, 'utf8').replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').replace(/\r/g, '\n'); }
function shaFile(p) { return crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex').toUpperCase(); }
function json(p) { try { return JSON.parse(read(p)); } catch { return {}; } }
function jsonl(p) {
  return read(p).split(/\r?\n/).filter((x) => x.trim().startsWith('{')).map((x) => JSON.parse(x));
}

for (const [k, p] of Object.entries(FILES)) check(`exists:${k}`, exists(p), p);

const verify = jsonl(FILES.verify);
const arch = jsonl(FILES.arch);
const archFull = jsonl(FILES.archFull);
const merge = json(FILES.merge);
const decisions = json(FILES.decisions);
const resolved = json(FILES.resolved);
const prd = read(FILES.prd);
const plan = read(FILES.plan);
const declog = read(FILES.declog);

const idsV = new Set(verify.map((x) => x.finding_id));
const idsA = new Set(arch.map((x) => x.finding_id));
const idsM = new Set((merge.findings || []).map((x) => x.finding_id));
check('verify_rows_26', verify.length === 26, String(verify.length));
check('arch_rows_26', arch.length === 26, String(arch.length));
check('arch_full_rows_26', archFull.length === 26, String(archFull.length));
const archVerdict = new Map(arch.map((x) => [x.finding_id, x.verdict]));
check('arch_full_same_verdicts', archFull.every((x) => archVerdict.get(x.finding_id) === x.verdict), 'arch full version differs');
check('verify_unique', idsV.size === 26, String(idsV.size));
check('arch_unique', idsA.size === 26, String(idsA.size));
check('coverage_same', idsV.size === 26 && [...idsV].every((x) => idsA.has(x)) && [...idsA].every((x) => idsV.has(x)), `${idsV.size}/${idsA.size}`);

const FIELDS = ['finding_id','verdict','reason','evidence_anchor','fact_conflict','executable'];
let fieldsOk = true;
for (const r of [...verify, ...arch]) {
  for (const f of FIELDS) if (typeof r[f] !== 'string' || !r[f].trim()) fieldsOk = false;
  if (!['accept','reject','needs-owner'].includes(r.verdict)) fieldsOk = false;
}
check('review_fields_complete', fieldsOk, 'missing field or bad verdict');

check('merge_rows_26', (merge.findings || []).length === 26, String((merge.findings || []).length));
check('merge_ids_26', idsM.size === 26, String(idsM.size));
check('merge_counts_pre_owner', merge.counts?.accept === 14 && merge.counts?.reject === 2 && merge.counts?.['needs-owner'] === 10, JSON.stringify(merge.counts));
const same = (merge.findings || []).filter((x) => x.merge_rule === 'both-same').length;
const conflicts = (merge.findings || []).filter((x) => x.merge_rule === 'reviewer-conflict').map((x) => x.finding_id).sort();
check('merge_same_22', same === 22, String(same));
check('merge_conflicts_4', conflicts.length === 4 && ['ACCEPTANCE-001','BOUNDARY-004','BOUNDARY-007','DEMAND-001'].every((x) => conflicts.includes(x)), conflicts.join(','));
const preAccept = (merge.findings || []).filter((x) => x.merged_verdict === 'accept');
check('pre_accept_has_anchor_and_acceptance', preAccept.length === 14 && preAccept.every((x) => x.evidence_anchor?.trim() && x.acceptance?.trim()), `${preAccept.length}`);
const preOwner = (merge.findings || []).filter((x) => x.merged_verdict === 'needs-owner');
check('pre_owner_has_key', preOwner.length === 10 && preOwner.every((x) => x.decisionKey?.trim()), `${preOwner.length}`);

const ds = decisions.decisions || [];
const dkeys = new Set(ds.map((d) => d.decisionKey));
const covered = new Set(ds.flatMap((d) => d.affected_findings || []));
check('decision_groups_7', ds.length === 7 && dkeys.size === 7, `${ds.length}/${dkeys.size}`);
check('decision_covers_10', covered.size === 10 && [...covered].every((x) => preOwner.some((o) => o.finding_id === x)), `${covered.size}`);
check('all_owner_choice_a', ds.every((d) => d.choice === 'A'), ds.map((d) => `${d.decisionKey}=${d.choice}`).join(','));
check('owner_metadata', ds.every((d) => d.decidedBy === 'Owner' && d.decidedAt === '2026-11-27T06:24:20+08:00' && d.status === 'active'), 'decidedBy/decidedAt/status');
check('decision_evidence', ds.every((d) => Array.isArray(d.evidence) && d.evidence.length >= 2), 'evidence');

const rf = resolved.findings || [];
const finalIds = new Set(rf.map((x) => x.finding_id));
check('resolved_rows_26', rf.length === 26 && finalIds.size === 26, `${rf.length}/${finalIds.size}`);
check('resolved_counts_23_3', resolved.final_counts?.accept === 23 && resolved.final_counts?.reject === 3, JSON.stringify(resolved.final_counts));
check('no_pending_owner', rf.every((x) => x.owner_status === (x.merged_verdict === 'needs-owner' ? 'decided' : 'not-required')), 'owner_status');
const b4 = rf.find((x) => x.finding_id === 'BOUNDARY-004');
check('b4_merged_into_demand003', b4?.final_verdict === 'reject' && b4?.resolution === 'merged-into-DEMAND-003', JSON.stringify(b4?.final_verdict));
const rejects = rf.filter((x) => x.final_verdict === 'reject').map((x) => x.finding_id).sort();
check('reject_ids_3', rejects.join(',') === 'ACCEPTANCE-003,ACCEPTANCE-009,BOUNDARY-004', rejects.join(','));
const finalAccept = rf.filter((x) => x.final_verdict === 'accept');
check('final_accept_anchor_and_acceptance', finalAccept.length === 23 && finalAccept.every((x) => x.evidence_anchor?.trim() && x.acceptance?.trim()), `${finalAccept.length}`);

check('prd_reviewed_source_hash', resolved.reviewed_source_hash === 'D362D419A0547B99CB05C6D0D7C05F77060C67AE08A64B6F890E4EE533FF0452', resolved.reviewed_source_hash);
check('prd_has_review_id', prd.includes('STEP08-MERGE-20261127'), 'review id missing');
check('prd_has_final_counts', prd.includes('accept 23 / reject 3'), 'counts missing');
const prdRows = (prd.match(/^\| (?:DEMAND|BOUNDARY|ACCEPTANCE)-\d{3} \|/gm) || []).length;
check('prd_table_26', prdRows === 26, String(prdRows));
check('prd_log_once', (prd.match(/^## 10\. Review Log$/gm) || []).length === 1, 'duplicate or missing review log');
check('prd_file_hash_matches_resolved', shaFile(FILES.prd) === resolved.prd_file_sha_after_log, `${shaFile(FILES.prd)} != ${resolved.prd_file_sha_after_log}`);
check('prd_no_pass_claim', !/结论[:：]\s*PASS/i.test(prd), 'claims PASS');

check('dec047_present', declog.includes('DEC-047 Step 08 交叉复核与 Owner 裁决'), 'missing DEC-047');
check('dec047_counts', declog.includes('accept 23 / reject 3'), 'counts missing');
check('plan_step08_x', /### Step 08: 交叉复核与 Owner 裁决 \[x\]/.test(plan), 'Step 08 not [x]');
check('plan_progress_x', /^\| 08 \| \[x\] \|/m.test(plan), 'progress row not [x]');
check('plan_review_note', plan.includes('Step 08 完成'), 'Review Log note missing');
check('plan_step07_still_x', /### Step 07: [^\n]*\[x\]/.test(plan), 'Step 07 regressed');

const ledgerRows = fs.readFileSync(FILES.ledger, 'utf8').split(/\r?\n/).filter(Boolean).map((x) => JSON.parse(x));
const vText = read(FILES.verify);
const aText = read(FILES.arch);
const vMsg = ledgerRows.find((x) => x.who === '谷粒·验收' && x.text === vText);
const aMsg = ledgerRows.find((x) => x.who === '谷粒·架构' && x.text === aText);
const archVersions = ledgerRows.filter((x) => x.who === '谷粒·架构' && (x.text || '').length > 1000).map((x) => (x.text || '').length).sort((a,b)=>a-b);
check('ledger_verify_message', Boolean(vMsg) && vText.length === 5746, `${vText.length}/${Boolean(vMsg)}`);
check('ledger_arch_message', Boolean(aMsg) && aText.length === 6072, `${aText.length}/${Boolean(aMsg)}`);
check('ledger_arch_versions', archVersions.join(',') === '6072,7143', archVersions.join(','));
check('verify_file_equals_ledger', vText === (vMsg?.text || ''), 'verify text mismatch');
check('arch_file_equals_ledger', aText === (aMsg?.text || ''), 'arch text mismatch');
check('merge_input_hashes', merge.inputs?.verify?.sha256 === shaFile(FILES.verify) && merge.inputs?.arch?.sha256 === shaFile(FILES.arch), 'input hash mismatch');

const failed = checks.filter((c) => !c.ok);
const status = failed.length === 0 ? 'STEP08_ACCEPTED' : 'STEP08_FAILED';
const result = {
  status,
  review_id: 'STEP08-MERGE-20261127',
  pre_owner_counts: merge.counts,
  final_counts: resolved.final_counts,
  owner_decision_groups: ds.length,
  conflicts,
  checks: checks.length,
  passed: checks.length - failed.length,
  failed,
  generated_at: new Date().toISOString(),
  evidence: {
    merge: FILES.merge,
    verify: FILES.verify,
    arch: FILES.arch,
    decisions: FILES.decisions,
    resolved: FILES.resolved,
    prd: FILES.prd,
    decision_log: FILES.declog,
    ledger: FILES.ledger,
  },
};
fs.writeFileSync(path.join(OUT_DIR, 'STEP-08-ACCEPTANCE.json'), JSON.stringify(result, null, 2) + '\n', 'utf8');
console.log(JSON.stringify(result, null, 2));
process.exit(status === 'STEP08_ACCEPTED' ? 0 : 2);
