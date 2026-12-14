#!/usr/bin/env node
/**
 * DSH-OPS Step 04 群目标证据闸门（只读）
 *
 * 用法：
 *   node scripts/check-goal-evidence.mjs
 *   node scripts/check-goal-evidence.mjs --strict
 *   node scripts/check-goal-evidence.mjs --state C:\Users\Administrator\.dsh\bot\state.json --goal "图书馆配·项目组" --strict
 *   node scripts/check-goal-evidence.mjs --fixture tests/fixtures/goal-gate/goal-pass.json --tasks tests/fixtures/goal-gate/tasks-fixture.json
 *
 * 退出码：0 通过；1 有阻断错误。
 * 不写 state，不改 goal；只读并打印结论。
 */
import { readFileSync, existsSync } from 'node:fs';
import { resolve, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const DEFAULT_STATE = process.env.DSH_BOT_STATE || 'C:\\Users\\Administrator\\.dsh\\bot\\state.json';
const DEFAULT_TASKS = join(ROOT, 'docs/projects/DSH-OPS/goal-gate.tasks.json');

const argv = process.argv.slice(2);
const opt = (name, fallback = '') => {
  const i = argv.indexOf(name);
  return i !== -1 && argv[i + 1] !== undefined ? argv[i + 1] : fallback;
};
const strict = argv.includes('--strict');
const statePath = resolve(opt('--state', DEFAULT_STATE));
const fixturePath = opt('--fixture', '');
const dataPath = fixturePath ? resolve(ROOT, fixturePath) : statePath;
const tasksPath = resolve(ROOT, opt('--tasks', DEFAULT_TASKS));
const goalName = opt('--goal', '');

const errors = [];
const warnings = [];
const fails = (m) => errors.push(m);
const warns = (m) => warnings.push(m);

const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const isStr = (v) => typeof v === 'string' && v.trim().length > 0;
const isDate = (v) => (typeof v === 'string' && !Number.isNaN(Date.parse(v))) || (typeof v === 'number' && Number.isFinite(v));
const WEIGHT = ['light', 'standard', 'heavy'];
const STAGE_STATUS = ['pending', 'active', 'passed'];
const GOAL_STATUS = ['drafting', 'active', 'paused', 'complete', 'stopped'];
const TASK_STATUS = ['pending', 'working', 'reported', 'done'];
const ID_RE = /^[A-Z][A-Z0-9]+-[A-Z0-9]+-\d{2}$/;

function readJson(file, label) {
  if (!existsSync(file)) {
    fails(`${label} 不存在：${file}`);
    return null;
  }
  try {
    return JSON.parse(readFileSync(file, 'utf8'));
  } catch (e) {
    fails(`${label} JSON 解析失败：${e.message}`);
    return null;
  }
}

function roomList(data) {
  if (!isObj(data)) return [];
  const rooms = data.rooms;
  if (Array.isArray(rooms)) return rooms.map((r, i) => ({ key: String(i), room: r }));
  if (isObj(rooms)) return Object.entries(rooms).map(([key, room]) => ({ key, room }));
  return [];
}

function taskIdOf(text) {
  const first = String(text ?? '').trim().split(/\s+/)[0] || '';
  return ID_RE.test(first) ? first : null;
}

function evidenceFacts(text) {
  const s = String(text ?? '');
  const pathRefs = [...s.matchAll(/(?:path|file|ref)=([^\s]+)/gi)].map((m) => m[1]);
  const sha256 = [...s.matchAll(/(?:sha256=)?([a-f0-9]{64})/gi)].map((m) => m[1]);
  const commands = [...s.matchAll(/(?:cmd|command)="([^"]+)"\s*(?:exit=(\d+))?/gi)].map((m) => ({ cmd: m[1], exit: m[2] }));
  const reviews = [...s.matchAll(/review(?:Ref)?=([^\s]+)\s*(?:verdict=)?([A-Z]+)/gi)].map((m) => ({ ref: m[1], verdict: m[2] }));
  const sql = /type=sql|result=["']?\s*0\s*diff|对账结果/i.test(s);
  return { pathRefs, sha256, commands, reviews, sql, raw: s };
}

// ---------- 任务元数据 ----------
const tasksMeta = readJson(tasksPath, '任务元数据');
const metaById = new Map();
if (isObj(tasksMeta)) {
  if (!isStr(tasksMeta.projectId)) fails('任务元数据缺 projectId');
  if (!isStr(tasksMeta.lessonsRef)) fails('任务元数据缺 lessonsRef');
  if (!Array.isArray(tasksMeta.stages) || tasksMeta.stages.length === 0) fails('任务元数据 stages 必须非空数组');
  for (const [si, stage] of (tasksMeta.stages ?? []).entries()) {
    if (!isObj(stage) || !isStr(stage.id)) { fails(`任务元数据 stages[${si}] 缺 id`); continue; }
    for (const [ti, task] of (Array.isArray(stage.tasks) ? stage.tasks : []).entries()) {
      const at = `任务元数据 ${stage.id}.tasks[${ti}]`;
      if (!isObj(task)) { fails(`${at} 必须是对象`); continue; }
      if (!ID_RE.test(String(task.id ?? ''))) fails(`${at}.id 不匹配任务编号`);
      if (metaById.has(task.id)) fails(`${at}.id 重复：${task.id}`);
      if (!WEIGHT.includes(task.weight)) fails(`${at}.weight 非法`);
      if (!isStr(task.task)) fails(`${at}.task 必须非空`);
      if (['standard', 'heavy'].includes(task.weight)) {
        for (const k of ['contractRef', 'planRef', 'reviewRef']) if (!isStr(task[k])) fails(`${at} weight=${task.weight} 但 ${k} 为空`);
      }
      metaById.set(task.id, { ...task, stage: stage.id });
    }
  }
}

const data = readJson(dataPath, fixturePath ? 'fixture' : 'state');
if (!data) finish();

const rooms = roomList(data);
if (rooms.length === 0) fails('state 中没有 rooms');
const targeted = rooms.filter(({ room }) => isObj(room) && isObj(room.goal) && (!goalName || room.name === goalName));
if (goalName && targeted.length === 0) fails(`找不到群 goal：${goalName}`);
if (targeted.length === 0) fails('没有找到任何 group goal；Step 04 尚未创建群目标');

let checkedStages = 0;
let passedStages = 0;

for (const { key, room } of targeted) {
  const goal = room.goal;
  const at = `room ${room.name || key}`;
  if (!isObj(goal)) continue;
  if (!GOAL_STATUS.includes(goal.status)) fails(`${at} goal.status 非法：${goal.status}`);
  if (goal.status === 'drafting') {
    warns(`${at} goal 仍是 drafting，尚未 start；跳过 pass 检查`);
    continue;
  }
  if (!isStr(goal.title)) fails(`${at} goal.title 为空`);
  if (!isStr(goal.objective)) fails(`${at} goal.objective 为空`);
  if (!isStr(goal.acceptance)) fails(`${at} goal.acceptance 为空`);
  if (!Array.isArray(goal.stages) || goal.stages.length === 0) { fails(`${at} goal.stages 为空`); continue; }
  if (!Number.isInteger(goal.current) || goal.current < -1 || goal.current >= goal.stages.length) {
    fails(`${at} goal.current 越界：${goal.current}`);
  }
  if (!isObj(goal.counter) || !Number.isInteger(goal.counter.stage) || !Number.isInteger(goal.counter.task)) {
    fails(`${at} goal.counter 缺 stage/task`);
  }
  for (const [i, stage] of goal.stages.entries()) {
    const sat = `${at} stage ${i + 1}`;
    if (!isObj(stage)) { fails(`${sat} 必须是对象`); continue; }
    if (!isStr(stage.title)) fails(`${sat} title 为空`);
    if (!isStr(stage.acceptance)) fails(`${sat} acceptance 为空`);
    if (!STAGE_STATUS.includes(stage.status)) fails(`${sat} status 非法：${stage.status}`);
    if (!Array.isArray(stage.tasks) || stage.tasks.length === 0) fails(`${sat} tasks 为空`);
    const acceptanceCount = String(stage.acceptance).split(/[;\n；]/).map((s) => s.trim()).filter(Boolean).length;
    if (acceptanceCount < 3 || acceptanceCount > 5) warns(`${sat} acceptance 条目数 ${acceptanceCount}，建议 3–5 条`);
    if (!Number.isInteger(stage.reworks)) warns(`${sat} 缺 reworks`);
    if (!Array.isArray(stage.tasks)) continue;
    const stageCode = (String(stage.title).match(/^(G\d)\b/) || [])[1] || null;

    const taskIds = [];
    for (const [ti, task] of stage.tasks.entries()) {
      const tat = `${sat} task ${ti + 1}`;
      if (!isObj(task)) { fails(`${tat} 必须是对象`); continue; }
      if (!isStr(task.botId)) fails(`${tat} botId 为空`);
      if (!isStr(task.task)) fails(`${tat} task 为空`);
      if (!TASK_STATUS.includes(task.status)) fails(`${tat} status 非法：${task.status}`);
      const id = taskIdOf(task.task);
      if (!id) {
        (strict ? fails : warns)(`${tat} 文本没有任务 ID 前缀：${String(task.task).slice(0, 50)}`);
        continue;
      }
      taskIds.push(id);
      const meta = metaById.get(id);
      if (!meta) {
        (strict ? fails : warns)(`${tat} 任务 ID 不在 goal-gate.tasks.json：${id}`);
        continue;
      }
      if (meta.stage !== stage.id && !(stageCode && meta.stage === stageCode)) fails(`${tat} 任务 ${id} 属于 ${meta.stage}，却挂在 ${stageCode ?? stage.id}`);
    }

    if (stage.status !== 'passed') continue;
    passedStages += 1;
    checkedStages += 1;
    const ev = evidenceFacts(stage.evidence);
    if (!isStr(stage.evidence)) fails(`${sat} pass 缺 evidence`);
    if (isStr(stage.evidence)) {
      if (!ev.pathRefs.length && !ev.sql) fails(`${sat} evidence 没有 file/path/ref 或 sql 结果`);
      if (strict) {
        if (!ev.pathRefs.length) fails(`${sat} strict：evidence 没有 path/file/ref`);
        if (!ev.sha256.length && !ev.commands.some((c) => c.exit === '0')) fails(`${sat} strict：evidence 没有 sha256 或 exit=0 命令`);
      }
      if (ev.commands.some((c) => c.exit && c.exit !== '0')) fails(`${sat} evidence 含失败命令 exit!=0`);
    }
    if (isStr(stage.evidence) && !isDate(stage.passedAt)) fails(`${sat} passed 但 passedAt 不可解析`);
    if (stage.tasks.some((t) => t.status !== 'done')) fails(`${sat} passed 但仍有 task 不是 done`);

    for (const id of taskIds) {
      const meta = metaById.get(id);
      if (!meta) continue;
      if (!['standard', 'heavy'].includes(meta.weight)) continue;
      if (!isStr(meta.reviewRef)) { fails(`${sat} 任务 ${id} 是 ${meta.weight}，缺 reviewRef`); continue; }
      const reviewPath = resolve(ROOT, meta.reviewRef);
      if (!existsSync(reviewPath)) {
        fails(`${sat} 任务 ${id} 的 review.json 不存在：${meta.reviewRef}`);
        continue;
      }
      let review;
      try { review = JSON.parse(readFileSync(reviewPath, 'utf8')); }
      catch (e) { fails(`${sat} 任务 ${id} 的 review.json 解析失败：${e.message}`); continue; }
      const verdict = review.verdict ?? review.reviewVerdict;
      if (verdict !== 'PASS') fails(`${sat} 任务 ${id} 的 review.json verdict=${verdict ?? '缺'}，不是 PASS`);
      if (isStr(review.reviewerModel) && isStr(review.executorModel) && review.reviewerModel === review.executorModel) {
        fails(`${sat} 任务 ${id} 写审同模型：${review.reviewerModel}`);
      }
    }

    // Evolution：有 standard/heavy 的阶段通过时，必须已有 3 条实质沉淀。
    const hasWeighted = taskIds.some((id) => ['standard', 'heavy'].includes(metaById.get(id)?.weight));
    if (hasWeighted) {
      const lessonsPath = resolve(ROOT, tasksMeta?.lessonsRef || '');
      if (!isStr(tasksMeta?.lessonsRef) || !existsSync(lessonsPath)) {
        fails(`${sat} 有 standard/heavy，但 lessons 文件不存在：${tasksMeta?.lessonsRef ?? '未配置'}`);
      } else {
        const text = readFileSync(lessonsPath, 'utf8');
        const lines = text.split(/\r?\n/);
        const substantive = lines.filter((line) => /^\s*(?:[-*]|\d+\.)\s+/.test(line) && line.replace(/^\s*(?:[-*]|\d+\.)\s+/, '').trim().length >= 20 && !/TODO|待补|占位/.test(line));
        if (substantive.length < 3) fails(`${sat} Evolution 实质条目 ${substantive.length}/3，不足 3 条`);
      }
    }
  }

  if (goal.status === 'complete') {
    if (goal.stages.some((s) => s.status !== 'passed')) fails(`${at} goal complete 但仍有 stage 未 passed`);
    if (!isStr(goal.summary)) fails(`${at} goal complete 缺 summary`);
    if (!isStr(goal.evidence)) fails(`${at} goal complete 缺 evidence`);
    const ge = evidenceFacts(goal.evidence);
    if (!ge.pathRefs.length && !ge.sha256.length && !ge.commands.some((c) => c.exit === '0')) fails(`${at} goal complete 的 evidence 没有可核验引用`);
    if (!isDate(goal.endedAt)) fails(`${at} goal complete 缺 endedAt`);
  }

  console.log(`\n[${room.name || key}] goal=${goal.status} ${goal.title}`);
  console.log(`  stages ${goal.stages.length} / passed ${goal.stages.filter((s) => s.status === 'passed').length} / current ${goal.current}`);
  for (const s of goal.stages) console.log(`  - ${s.status.padEnd(7)} ${s.title}${s.status === 'passed' ? '  evidence=' + (s.evidence ? '有' : '空') : ''}`);
}

finish();

function finish() {
  const summary = {
    data: dataPath,
    tasks: tasksPath,
    goal: goalName || '*',
    stages: checkedStages,
    passed: passedStages,
    errors: errors.length,
    warnings: warnings.length,
  };
  if (warnings.length) {
    console.log(`⚠️  警告 ${warnings.length} 条`);
    for (const w of warnings) console.log(`  - ${w}`);
  }
  if (errors.length) {
    console.error(`❌ goal-evidence 检查失败 ${errors.length} 条`);
    for (const e of errors) console.error(`  - ${e}`);
    console.error(`\n数据：${summary.data}`);
    process.exit(1);
  }
  console.log('✅ goal-evidence 检查通过');
  console.log(`   检查 ${summary.stages} 个已通过阶段；阻断 0；警告 ${summary.warnings}`);
  console.log(`   数据：${summary.data}`);
  process.exit(0);
}
