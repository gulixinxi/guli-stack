#!/usr/bin/env node
/**
 * DSH-OPS Step 05 记忆隔离检查（只读）
 *
 * 用法：
 *   node scripts/check-memory-isolation.mjs
 *   node scripts/check-memory-isolation.mjs --state C:\Users\Administrator\.dsh\bot\state.json --memory C:\Users\Administrator\.dsh\bot\memory
 *
 * 退出码：0 通过；1 有阻断错误。
 * 不写 state、不改记忆；只读并打印结论。
 */
import { readFileSync, existsSync, readdirSync } from 'node:fs';
import { resolve, join } from 'node:path';

const opt = (name, fallback = '') => {
  const i = process.argv.indexOf(name);
  return i !== -1 && process.argv[i + 1] !== undefined ? process.argv[i + 1] : fallback;
};
const statePath = resolve(opt('--state', 'C:\\Users\\Administrator\\.dsh\\bot\\state.json'));
const memoryRoot = resolve(opt('--memory', 'C:\\Users\\Administrator\\.dsh\\bot\\memory'));
const errors = [];
const warnings = [];
const fails = (m) => errors.push(m);
const warns = (m) => warnings.push(m);

const read = (file) => {
  try { return readFileSync(file, 'utf8'); } catch { return null; }
};
const mdFiles = (dir) => {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).filter((n) => n.endsWith('.md')).map((n) => join(dir, n));
};
const state = JSON.parse(readFileSync(statePath, 'utf8'));
const rooms = Object.entries(state.rooms ?? {});
const bots = Object.entries(state.bots ?? {});

// 项目专属词：Bot 私有记忆里出现即视为串项目事实。
const projectTerms = [];
for (const [id, room] of rooms) {
  projectTerms.push(id, room.name, room.name.replace(/·项目组$/, ''));
  if (room.goal?.id) projectTerms.push(room.goal.id);
  if (room.goal?.title) projectTerms.push(room.goal.title);
}
projectTerms.push('LIBRETAIL', 'goal-libretail-20261126');
const uniqueTerms = [...new Set(projectTerms.filter(Boolean))];
const forbidden = [
  ...uniqueTerms.map((t) => ({ name: `项目词 ${t}`, re: new RegExp(t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i') })),
  { name: '客户字段', re: /客户(?:名|名称|编号)?\s*[:：]/ },
  { name: '价格字段', re: /(?:报价|价格|折扣|合同价)\s*[:：]/ },
  { name: '合同号', re: /合同(?:号|编号)\s*[:：]/ },
];

// 1) Bot 私有记忆不得含项目专属事实。
for (const [id, bot] of bots) {
  const dir = join(memoryRoot, 'bots', id);
  for (const file of mdFiles(dir)) {
    const text = read(file) ?? '';
    const lines = text.split(/\r?\n/).filter((l) => /^\s*[-*]\s+/.test(l));
    for (const line of lines) {
      for (const f of forbidden) {
        if (f.re.test(line)) fails(`Bot 记忆含项目事实：${bot.name} ${file} → ${f.name}`);
      }
    }
  }
}

// 1b) 记忆快照也不得残留项目事实；旧快照会随 Session 继续注入。
for (const file of mdFiles(join(memoryRoot, 'snapshots'))) {
  const text = read(file) ?? '';
  for (const f of forbidden) {
    if (f.re.test(text)) fails(`记忆快照含项目事实：${file} → ${f.name}`);
  }
}

// 2) 项目事实必须在对应群记忆里。
const groupExpect = [
  { room: '图书馆配·项目组', must: ['goal-libretail-20261126', '4b74'] },
  { room: '谷粒官网', must: ['09a7'] },
];
for (const item of groupExpect) {
  const room = rooms.find(([, r]) => r.name === item.room);
  if (!room) { fails(`找不到项目群：${item.room}`); continue; }
  const file = join(memoryRoot, 'groups', room[0], 'MEMORY.md');
  const text = read(file);
  if (text === null) { fails(`群记忆不存在：${file}`); continue; }
  for (const m of item.must) if (!text.includes(m)) fails(`${item.room} 群记忆缺 ${m}`);
}

// 3) 团队记忆必须有 projectId 进场规则，不能只有 Bot 私有记忆知道。
const team = read(join(memoryRoot, 'team', 'shared.md')) ?? '';
if (!team.includes('projectId')) fails('team/shared.md 缺 projectId 规则');
if (!team.includes('7c1d')) fails('team/shared.md 缺 Step05 进场规则条目');

// 4) 所有 Bot 的 instructions 都必须带同一条进场规则。
for (const [, bot] of bots) {
  const text = String(bot.instructions ?? '');
  if (!text.includes('接活必须带 `projectId`')) fails(`Bot 指令缺 projectId 规则：${bot.name}`);
  if (!text.includes('直接单聊只做方法咨询')) fails(`Bot 指令缺单聊边界：${bot.name}`);
  if (!text.includes('绝不写入 Bot 私有记忆')) fails(`Bot 指令缺“项目事实不写 Bot 记忆”：${bot.name}`);
}

// 5) 源码边界：群记忆只在 roomId 存在且成员匹配时注入；Bot 单聊 roomId 为 undefined。
const memorySource = resolve('C:\\Users\\Administrator\\.dsh\\profiles\\desktop\\node_modules\\ds-bot\\src\\host\\memory.js');
const source = read(memorySource) ?? '';
if (!source.includes('const roomId = roomIdOf(agent.id)')) fails('memory.js 缺 roomIdOf 守卫');
if (!source.includes("roomId !== undefined && rt.roomOf(roomId)?.members.includes(bot.id) === true")) fails('memory.js 缺成员守卫');
if (!source.includes('if (snapshot !== undefined) front.push(snapshot)')) fails('memory.js 缺 groupSnapshot 注入守卫');

console.log(`state=${statePath}`);
console.log(`memory=${memoryRoot}`);
console.log(`bots=${bots.length} rooms=${rooms.length} projectTerms=${uniqueTerms.length}`);
if (warnings.length) {
  console.log(`⚠️  警告 ${warnings.length} 条`);
  for (const w of warnings) console.log(`  - ${w}`);
}
if (errors.length) {
  console.error(`❌ 记忆隔离检查失败 ${errors.length} 条`);
  for (const e of errors) console.error(`  - ${e}`);
  process.exit(1);
}
console.log('✅ 记忆隔离检查通过');
console.log('    Bot 私有记忆无项目词；群记忆有项目事实；团队记忆有 projectId 规则；源码有 roomId/成员守卫。');
