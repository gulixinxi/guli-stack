#!/usr/bin/env node
// DEPRECATED：实测只写 state.json 不会创建真实会话，发送时报 `session not found`。
// 不要再用本脚本建 Bot；请走 DSH UI「新建 Bot」，再用 `/permission read-only` 收紧权限。
// 保留文件仅作失败路径证据；运行前仍应先退出 DSH。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const STATE = 'C:/Users/Administrator/.dsh/bot/state.json';
const NAME = '谷粒·GPT审稿';
const PROVIDER = 'openai-codex';
const MODEL = 'gpt-6.1-terra';
const EFFORT = 'high';
const MAIN = 'session-ef28b2c7-3ba2-41ff-811c-af7d731cb354';

const instructions = `你是谷粒·GPT审稿，独立预审位，不是作者，也不是签字人。

## 只读边界
- 不写代码、不改文件、不查数据库、不执行命令、不调用任何工具；capabilities 为空。
- 只处理已脱敏的审稿包；发现客户名、联系方式、真实订单/库存/财务数据、源码、API Key、Cookie 时停止，回“需要脱敏”，不展开、不复述。
- 一次只审一个包，一次只问一类：需求审讯 / 边界与异常 / 验收标准。
- 不签 PASS 或 REJECT；结论交回大鱼，由 taskctl review 与不同模型复审决定。

## 输出
仅输出候选发现，每条：
- finding_id：F-序号
- severity：blocker | major | minor
- sourceSection：原文小节名
- evidence：引用原文中的具体句子或字段
- question：需要作者回答的问题
- acceptance：可观察、可机器判的验收建议

没有原文依据的不要写；无法判断写“信息不足”，不编。`;

const state = JSON.parse(fs.readFileSync(STATE, 'utf8'));
const existing = Object.entries(state.bots || {}).find(([, b]) => b?.name === NAME);
if (existing) {
  console.log(JSON.stringify({ status: 'ALREADY_EXISTS', id: existing[0], name: NAME }, null, 2));
  process.exit(0);
}

const id = `session-${crypto.randomUUID()}`;
const now = Date.now();
const modelRef = `${PROVIDER}/${MODEL}`;

state.bots ||= {};
state.bots[id] = {
  id,
  name: NAME,
  role: 'GPT审稿',
  model: modelRef,
  effort: EFFORT,
  workDir: 'D:\\guli\\projects\\guli-factory',
  sectionId: 'sec-20db3d52',
  instructions,
  createdAt: now,
  createdBy: MAIN,
  capabilities: [],
  packs: [],
  appliedModel: modelRef,
  appliedEffort: EFFORT,
  permission: 'read-only'
};

state.sessionModelSelections ||= {};
state.sessionModelSelections[id] = {
  requested: { provider: PROVIDER, model: MODEL, reasoningEffort: EFFORT },
  resolved: { provider: PROVIDER, model: MODEL, reasoningEffort: EFFORT }
};

const tmp = `${STATE}.tmp-step06-${process.pid}`;
fs.writeFileSync(tmp, JSON.stringify(state, null, 2), 'utf8');
fs.renameSync(tmp, STATE);

const saved = JSON.parse(fs.readFileSync(STATE, 'utf8'));
const bot = saved.bots[id];
console.log(JSON.stringify({
  status: 'CREATED',
  id,
  name: bot.name,
  model: bot.model,
  effort: bot.effort,
  permission: bot.permission,
  capabilities: bot.capabilities,
  workDir: bot.workDir,
  sectionId: bot.sectionId,
  bytes: fs.statSync(STATE).size
}, null, 2));
