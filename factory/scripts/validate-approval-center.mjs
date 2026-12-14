#!/usr/bin/env node
/**
 * DSH-OPS Step 02 最小校验器
 *
 * 用法：
 *   node scripts/validate-approval-center.mjs
 *   node scripts/validate-approval-center.mjs docs/projects/DSH-OPS/contracts/samples/approval-center.sample.json
 *   node scripts/validate-approval-center.mjs <data.json> --strict-files
 *
 * 不依赖第三方 JSON Schema 库；schema 文件本身会被解析检查，数据按本脚本的硬规则校验。
 * 退出码：0 通过；1 有错误。
 */
import { readFileSync, existsSync } from 'node:fs';
import { resolve, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const DEFAULT_DATA = join(ROOT, 'docs/projects/DSH-OPS/contracts/samples/approval-center.sample.json');
const SCHEMA_PATH = join(ROOT, 'docs/projects/DSH-OPS/contracts/approval-center.schema.json');

const argv = process.argv.slice(2);
const strictFiles = argv.includes('--strict-files');
const dataArg = argv.find((a) => !a.startsWith('--'));
const DATA_PATH = resolve(ROOT, dataArg || DEFAULT_DATA);

const errors = [];
const warnings = [];
const err = (m) => errors.push(m);
const warn = (m) => warnings.push(m);

const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const isStr = (v) => typeof v === 'string' && v.trim().length > 0;
const isStrOrNull = (v) => v === null || isStr(v);
const isBool = (v) => typeof v === 'boolean';
const isArr = (v) => Array.isArray(v);
const isDate = (v) => typeof v === 'string' && !Number.isNaN(Date.parse(v));
const uniq = (arr) => new Set(arr).size === arr.length;
const GATE_NAMES = ['Critical', 'Fetch', 'Thinking', 'Execution', 'Review', 'MetaReview', 'Verification', 'Evolution'];
const WEIGHTS = ['light', 'standard', 'heavy'];
const KINDS = ['question', 'approval', 'decision'];
const STATUSES = ['open', 'answered', 'superseded', 'closed'];
const GATE_STATUSES = ['not_started', 'running', 'waiting_review', 'verified', 'stopped'];
const GROUP_RE = /^session-[a-zA-Z0-9-]+$/;
const PROJECT_RE = /^[A-Z][A-Z0-9_-]{2,31}$/;
const TASK_RE = /^[A-Z][A-Z0-9_-]{2,63}$/;
const ITEM_RE = /^pi-[a-zA-Z0-9_-]+$/;
const EVIDENCE_RE = /^ev-[a-zA-Z0-9_-]+$/;
const POLICY_RE = /^POLICY-[A-Z0-9_-]+$/;
const DECISION_KEY_RE = /^[A-Z][A-Z0-9_-]{2,31}:[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+$/;

function readJson(file, label) {
  if (!existsSync(file)) {
    err(`${label} 不存在：${file}`);
    return null;
  }
  try {
    return JSON.parse(readFileSync(file, 'utf8'));
  } catch (e) {
    err(`${label} JSON 解析失败：${e.message}`);
    return null;
  }
}

// 先检查 schema 本身能解析，避免“数据过了但 schema 坏了”。
const schema = readJson(SCHEMA_PATH, 'schema');
if (schema) {
  if (schema.version) err('schema 不应有顶层 version；数据版本放在数据里');
  if (!isObj(schema.$defs)) err('schema 缺 $defs');
  for (const name of ['Project', 'PendingItem', 'Decision', 'Evidence', 'GatePolicy']) {
    if (!isObj(schema.$defs?.[name])) err(`schema 缺 $defs.${name}`);
  }
}

const data = readJson(DATA_PATH, '数据');
if (!data) finish();

if (!isObj(data)) err('顶层必须是对象');
else {
  if (data.version !== '1.0') err(`version 必须是 1.0，当前 ${JSON.stringify(data.version)}`);
  if (!isDate(data.generatedAt)) err('generatedAt 必须是可解析日期');
  for (const key of ['projects', 'pendingItems', 'decisions', 'evidence', 'gatePolicies']) {
    if (!isArr(data[key])) err(`${key} 必须是数组`);
  }
  if (isArr(data.projects) && data.projects.length < 1) err('projects 至少 1 个');
  if (isArr(data.gatePolicies) && data.gatePolicies.length < 3) err('gatePolicies 至少 3 个（light/standard/heavy）');
}

// ---------- 项目 ----------
const projects = isArr(data.projects) ? data.projects : [];
const projectById = new Map();
for (const [i, p] of projects.entries()) {
  const at = `projects[${i}]`;
  if (!isObj(p)) { err(`${at} 必须是对象`); continue; }
  for (const k of ['id', 'name', 'status', 'owner', 'groupId', 'contractRef', 'weightPolicy', 'createdAt']) {
    if (!(k in p)) err(`${at}.${k} 缺失`);
  }
  if (!PROJECT_RE.test(String(p.id ?? ''))) err(`${at}.id 不匹配项目编号规则`);
  if (projectById.has(p.id)) err(`${at}.id 重复：${p.id}`);
  projectById.set(p.id, p);
  if (!isStr(p.name)) err(`${at}.name 必须是非空字符串`);
  if (!['active', 'paused', 'closed'].includes(p.status)) err(`${at}.status 非法`);
  if (!isStr(p.owner)) err(`${at}.owner 必须是非空字符串`);
  if (!GROUP_RE.test(String(p.groupId ?? ''))) err(`${at}.groupId 不匹配 session-* 规则`);
  if (!isStr(p.contractRef)) err(`${at}.contractRef 必须是非空字符串`);
  if (strictFiles && isStr(p.contractRef) && !existsSync(resolve(ROOT, p.contractRef))) {
    err(`${at}.contractRef 文件不存在：${p.contractRef}`);
  }
  if (!isObj(p.weightPolicy)) {
    err(`${at}.weightPolicy 必须是对象`);
  } else {
    for (const w of WEIGHTS) if (!isStr(p.weightPolicy[w])) err(`${at}.weightPolicy.${w} 缺失或是空`);
  }
  if (!isDate(p.createdAt)) err(`${at}.createdAt 必须是可解析日期`);
}

// ---------- GatePolicy ----------
const gatePolicies = isArr(data.gatePolicies) ? data.gatePolicies : [];
const policyById = new Map();
const policyByWeight = new Map();
for (const [i, g] of gatePolicies.entries()) {
  const at = `gatePolicies[${i}]`;
  if (!isObj(g)) { err(`${at} 必须是对象`); continue; }
  for (const k of ['id', 'weight', 'contractRequired', 'capabilityRequired', 'planRequired', 'reviewRequired', 'lessonsRequired', 'requiredGates']) {
    if (!(k in g)) err(`${at}.${k} 缺失`);
  }
  if (!POLICY_RE.test(String(g.id ?? ''))) err(`${at}.id 不匹配 POLICY-* 规则`);
  if (policyById.has(g.id)) err(`${at}.id 重复：${g.id}`);
  policyById.set(g.id, g);
  if (!WEIGHTS.includes(g.weight)) err(`${at}.weight 非法`);
  if (policyByWeight.has(g.weight)) err(`${at}.weight 重复：${g.weight}`);
  policyByWeight.set(g.weight, g);
  for (const flag of ['contractRequired', 'capabilityRequired', 'planRequired', 'reviewRequired', 'lessonsRequired']) {
    if (!isBool(g[flag])) err(`${at}.${flag} 必须是布尔值`);
  }
  if (!isArr(g.requiredGates)) err(`${at}.requiredGates 必须是数组`);
  else {
    if (!uniq(g.requiredGates)) err(`${at}.requiredGates 不能重复`);
    for (const gate of g.requiredGates) if (!GATE_NAMES.includes(gate)) err(`${at}.requiredGates 含未知闸门：${gate}`);
    if (g.reviewRequired && !g.requiredGates.includes('Review')) err(`${at} reviewRequired=true 但 requiredGates 没 Review`);
    if (g.lessonsRequired && !g.requiredGates.includes('Evolution')) err(`${at} lessonsRequired=true 但 requiredGates 没 Evolution`);
  }
}
for (const w of WEIGHTS) if (!policyByWeight.has(w)) err(`缺少 ${w} 的 GatePolicy`);

// 项目 weightPolicy 必须指向已存在、且权重匹配的 policy。
for (const [i, p] of projects.entries()) {
  if (!isObj(p.weightPolicy)) continue;
  for (const w of WEIGHTS) {
    const ref = p.weightPolicy[w];
    if (!isStr(ref)) continue;
    const policy = policyById.get(ref);
    if (!policy) err(`projects[${i}].weightPolicy.${w} 指向不存在的 policy：${ref}`);
    else if (policy.weight !== w) err(`projects[${i}].weightPolicy.${w} 指向了 ${policy.weight} 的 policy：${ref}`);
  }
}

// ---------- Evidence ----------
const evidence = isArr(data.evidence) ? data.evidence : [];
const evidenceById = new Map();
for (const [i, e] of evidence.entries()) {
  const at = `evidence[${i}]`;
  if (!isObj(e)) { err(`${at} 必须是对象`); continue; }
  for (const k of ['id', 'type', 'ref', 'capturedAt']) if (!(k in e)) err(`${at}.${k} 缺失`);
  if (!EVIDENCE_RE.test(String(e.id ?? ''))) err(`${at}.id 不匹配 ev-* 规则`);
  if (evidenceById.has(e.id)) err(`${at}.id 重复：${e.id}`);
  evidenceById.set(e.id, e);
  if (!['file', 'command', 'sql', 'review', 'url', 'text'].includes(e.type)) err(`${at}.type 非法`);
  if (!isStr(e.ref)) err(`${at}.ref 必须是非空字符串`);
  if (strictFiles && e.type === 'file' && isStr(e.ref) && !existsSync(resolve(ROOT, e.ref))) {
    err(`${at}.ref 文件不存在：${e.ref}`);
  }
  if (!isDate(e.capturedAt)) err(`${at}.capturedAt 必须是可解析日期`);
  if ('sha256' in e && e.sha256 !== null && !/^[a-f0-9]{64}$/.test(String(e.sha256))) {
    err(`${at}.sha256 必须是 64 位小写十六进制或 null`);
  }
  if (e.reviewVerdict !== undefined && e.reviewVerdict !== null && !['PASS', 'REJECT'].includes(e.reviewVerdict)) {
    err(`${at}.reviewVerdict 非法`);
  }
  if (e.type === 'review' && !['PASS', 'REJECT'].includes(e.reviewVerdict)) {
    err(`${at} type=review 必须带 reviewVerdict=PASS|REJECT`);
  }
  if (e.reviewVerdict === 'PASS' && isStr(e.reviewerModel) && isStr(e.executorModel) && e.reviewerModel === e.executorModel) {
    err(`${at} 写审同模型：reviewerModel 与 executorModel 相同（${e.reviewerModel}）`);
  }
}

// ---------- PendingItem ----------
const items = isArr(data.pendingItems) ? data.pendingItems : [];
const itemById = new Map();
const tasks = new Map(); // taskId -> { deps: string[] }
for (const [i, it] of items.entries()) {
  const at = `pendingItems[${i}]`;
  if (!isObj(it)) { err(`${at} 必须是对象`); continue; }
  for (const k of ['id', 'projectId', 'taskId', 'kind', 'weight', 'sourceBotId', 'groupId', 'title', 'detail', 'options', 'defaultOption', 'blockingSince', 'createdAt', 'status', 'gateStatus', 'answerEndpoint', 'evidenceRefs']) {
    if (!(k in it)) err(`${at}.${k} 缺失`);
  }
  if (!ITEM_RE.test(String(it.id ?? ''))) err(`${at}.id 不匹配 pi-* 规则`);
  if (itemById.has(it.id)) err(`${at}.id 重复：${it.id}`);
  itemById.set(it.id, it);
  if (!projectById.has(it.projectId)) err(`${at}.projectId 不存在：${it.projectId}`);
  if (!TASK_RE.test(String(it.taskId ?? ''))) err(`${at}.taskId 不匹配任务编号规则`);
  if (!KINDS.includes(it.kind)) err(`${at}.kind 非法`);
  if (!WEIGHTS.includes(it.weight)) err(`${at}.weight 非法`);
  if (!isStr(it.sourceBotId)) err(`${at}.sourceBotId 必须是非空字符串`);
  if (!GROUP_RE.test(String(it.groupId ?? ''))) err(`${at}.groupId 不匹配 session-* 规则`);
  const project = projectById.get(it.projectId);
  if (project && project.groupId !== it.groupId) err(`${at}.groupId 与项目群不一致：${it.groupId} != ${project.groupId}`);
  if (!isStr(it.title)) err(`${at}.title 必须是非空字符串`);
  if (typeof it.detail !== 'string') err(`${at}.detail 必须是字符串`);
  if (!isArr(it.options) || !it.options.every(isStr)) err(`${at}.options 必须是非空字符串数组`);
  if (it.defaultOption !== null && !isStr(it.defaultOption)) err(`${at}.defaultOption 必须是字符串或 null`);
  if (isStr(it.defaultOption) && isArr(it.options) && !it.options.includes(it.defaultOption)) {
    err(`${at}.defaultOption 不在 options 中`);
  }
  if (it.kind === 'approval' && isArr(it.options) && it.options.length < 2) err(`${at} approval 至少需要 2 个选项`);
  if (!isDate(it.blockingSince)) err(`${at}.blockingSince 必须是可解析日期`);
  if (!isDate(it.createdAt)) err(`${at}.createdAt 必须是可解析日期`);
  if (it.updatedAt !== undefined && !isDate(it.updatedAt)) err(`${at}.updatedAt 必须是可解析日期`);
  if (!STATUSES.includes(it.status)) err(`${at}.status 非法`);
  if (!GATE_STATUSES.includes(it.gateStatus)) err(`${at}.gateStatus 非法`);
  if (!isStr(it.answerEndpoint)) err(`${at}.answerEndpoint 必须是非空字符串`);
  if (!isArr(it.evidenceRefs) || !it.evidenceRefs.every(isStr)) err(`${at}.evidenceRefs 必须是非空字符串数组`);
  else for (const ref of it.evidenceRefs) if (!evidenceById.has(ref)) err(`${at}.evidenceRefs 指向不存在的证据：${ref}`);

  if (!isArr(it.dependsOn) || !it.dependsOn.every(isStr)) err(`${at}.dependsOn 必须是字符串数组`);
  else if (it.dependsOn.includes(it.taskId)) err(`${at}.dependsOn 不能依赖自己`);
  if (!isStrOrNull(it.parallelGroup)) err(`${at}.parallelGroup 必须是字符串或 null`);
  if (!isStrOrNull(it.contractRef)) err(`${at}.contractRef 必须是字符串或 null`);
  if (!isStrOrNull(it.planRef)) err(`${at}.planRef 必须是字符串或 null`);
  if (!isStrOrNull(it.dedupeRef)) err(`${at}.dedupeRef 必须是字符串或 null`);
  if (!isStrOrNull(it.capabilityRef)) err(`${at}.capabilityRef 必须是字符串或 null`);
  if (!isStrOrNull(it.reviewRef)) err(`${at}.reviewRef 必须是字符串或 null`);
  if (!isStrOrNull(it.preReviewRef)) err(`${at}.preReviewRef 必须是字符串或 null`);
  if (!isStrOrNull(it.supersededBy)) err(`${at}.supersededBy 必须是字符串或 null`);
  if (strictFiles && isStr(it.planRef) && !existsSync(resolve(ROOT, it.planRef))) {
    err(`${at}.planRef 文件不存在：${it.planRef}`);
  }

  // Meta-Kim：标准/重单必须有合同、规划、查重、能力依据。
  if (['standard', 'heavy'].includes(it.weight)) {
    for (const k of ['contractRef', 'planRef', 'dedupeRef', 'capabilityRef']) {
      if (!isStr(it[k])) err(`${at} weight=${it.weight} 但 ${k} 为空`);
    }
  }

  // 已完成（verified）的 standard/heavy 必须有复审；复审证据必须 PASS 且写审不同模型。
  if (['standard', 'heavy'].includes(it.weight) && it.gateStatus === 'verified') {
    if (!isStr(it.reviewRef)) err(`${at} gateStatus=verified 但缺 reviewRef`);
    else if (evidenceById.has(it.reviewRef)) {
      const rev = evidenceById.get(it.reviewRef);
      if (rev.reviewVerdict !== 'PASS') err(`${at}.reviewRef 指向的复审不是 PASS`);
    }
  }

  if (it.status === 'superseded') {
    if (!isStr(it.supersededBy)) err(`${at} status=superseded 但缺 supersededBy`);
    else if (!itemById.has(it.supersededBy)) err(`${at}.supersededBy 指向不存在的 pending item：${it.supersededBy}`);
  }

  // 同一 taskId 的多条 pending item，依赖声明必须一致。
  if (tasks.has(it.taskId)) {
    const prev = tasks.get(it.taskId);
    if (JSON.stringify(prev.deps) !== JSON.stringify(it.dependsOn)) {
      err(`${at} taskId=${it.taskId} 与同任务其他条目的 dependsOn 不一致`);
    }
  } else {
    tasks.set(it.taskId, { deps: it.dependsOn });
  }
}

// dependsOn 无环；未知依赖只警告，允许快照只含部分任务。
const visiting = new Set();
const visited = new Set();
function visit(taskId, stack) {
  if (visiting.has(taskId)) {
    err(`dependsOn 成环：${[...stack, taskId].join(' -> ')}`);
    return;
  }
  if (visited.has(taskId)) return;
  visiting.add(taskId);
  const deps = tasks.get(taskId)?.deps || [];
  for (const dep of deps) {
    if (!tasks.has(dep)) {
      warn(`task ${taskId} 依赖的 ${dep} 不在本次快照中（可能已完成或未纳入）`);
      continue;
    }
    visit(dep, [...stack, taskId]);
  }
  visiting.delete(taskId);
  visited.add(taskId);
}
for (const taskId of tasks.keys()) visit(taskId, []);

// ---------- Decision ----------
const decisions = isArr(data.decisions) ? data.decisions : [];
const decisionGroups = new Map();
for (const [i, d] of decisions.entries()) {
  const at = `decisions[${i}]`;
  if (!isObj(d)) { err(`${at} 必须是对象`); continue; }
  for (const k of ['projectId', 'decisionKey', 'value', 'decidedBy', 'decidedAt', 'status', 'supersededBy', 'evidenceRefs', 'source']) {
    if (!(k in d)) err(`${at}.${k} 缺失`);
  }
  if (!projectById.has(d.projectId)) err(`${at}.projectId 不存在：${d.projectId}`);
  if (!DECISION_KEY_RE.test(String(d.decisionKey ?? ''))) err(`${at}.decisionKey 不匹配 <projectId>:<topic>:<scope> 规则`);
  else if (String(d.decisionKey).split(':')[0] !== d.projectId) err(`${at}.decisionKey 前缀不是 projectId`);
  if (!['owner', 'bot', 'gpt', 'system'].includes(d.source)) err(`${at}.source 非法`);
  if (!isStr(d.decidedBy)) err(`${at}.decidedBy 必须是非空字符串`);
  if (!isDate(d.decidedAt)) err(`${at}.decidedAt 必须是可解析日期`);
  if (!['active', 'superseded', 'closed'].includes(d.status)) err(`${at}.status 非法`);
  if (!isStrOrNull(d.supersededBy)) err(`${at}.supersededBy 必须是字符串或 null`);
  if (!isArr(d.evidenceRefs) || !d.evidenceRefs.every(isStr)) err(`${at}.evidenceRefs 必须是非空字符串数组`);
  else for (const ref of d.evidenceRefs) if (!evidenceById.has(ref)) err(`${at}.evidenceRefs 指向不存在的证据：${ref}`);
  if (d.status === 'superseded' && !isStr(d.supersededBy)) err(`${at} status=superseded 但缺 supersededBy`);

  const key = `${d.projectId}|${d.decisionKey}`;
  if (!decisionGroups.has(key)) decisionGroups.set(key, []);
  decisionGroups.get(key).push({ d, at });
}

for (const [key, group] of decisionGroups.entries()) {
  if (group.length === 1) continue;
  const active = group.filter((x) => x.d.status === 'active');
  if (active.length !== 1) err(`decision ${key} 有 ${active.length} 条 active，必须恰好 1 条`);
  for (const x of group) {
    if (x.d.status === 'superseded' && !isStr(x.d.supersededBy)) err(`${x.at} 同 key 重复项必须写 supersededBy`);
  }
}

// 同一项目 + 同一 decisionKey 的 pending decision 不能并存活；这里只做提示，
// 真正的唯一性由 decisions 表的 active 规则兜底。
const pendingDecisionKeys = items.filter((x) => x.kind === 'decision').map((x) => `${x.projectId}|${x.taskId}`);
for (const key of new Set(pendingDecisionKeys)) {
  if (pendingDecisionKeys.filter((x) => x === key).length > 1) {
    warn(`pendingItems 中同一任务有多个 decision 条目：${key}；请在 decisions 表收敛`);
  }
}

finish();

function finish() {
  const parallelGroups = new Map();
  if (isArr(data?.pendingItems)) {
    for (const it of data.pendingItems) {
      if (!isObj(it) || !isStr(it.parallelGroup)) continue;
      parallelGroups.set(it.parallelGroup, (parallelGroups.get(it.parallelGroup) || 0) + 1);
    }
  }
  const summary = {
    data: DATA_PATH,
    projects: isArr(data?.projects) ? data.projects.length : 0,
    pendingItems: isArr(data?.pendingItems) ? data.pendingItems.length : 0,
    decisions: isArr(data?.decisions) ? data.decisions.length : 0,
    evidence: isArr(data?.evidence) ? data.evidence.length : 0,
    gatePolicies: isArr(data?.gatePolicies) ? data.gatePolicies.length : 0,
    parallelGroups: [...parallelGroups.entries()].map(([name, count]) => `${name}:${count}`),
  };
  if (warnings.length) {
    console.log(`⚠️  警告 ${warnings.length} 条`);
    for (const w of warnings) console.log(`  - ${w}`);
  }
  if (errors.length) {
    console.error(`❌ 校验失败 ${errors.length} 条`);
    for (const e of errors) console.error(`  - ${e}`);
    console.error(`\n数据：${DATA_PATH}`);
    process.exit(1);
  }
  console.log('✅ approval-center 校验通过');
  console.log(`   项目 ${summary.projects} / 待确认 ${summary.pendingItems} / 决策 ${summary.decisions} / 证据 ${summary.evidence} / 策略 ${summary.gatePolicies}`);
  if (summary.parallelGroups.length) console.log(`   并行组 ${summary.parallelGroups.join('，')}`);
  console.log(`   数据：${summary.data}`);
  process.exit(0);
}
