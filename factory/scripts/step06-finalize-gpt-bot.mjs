// DEPRECATED：`bot.permission='read-only'` 不会改写已有会话，直接改会话缓存也会被 DSH 覆盖。
// 正确路径：DSH UI 新建 Bot → 发送前用 `/permission read-only` 写会话事件。
// 本脚本仅保留为“错误路径”证据；不要在没有备份的情况下重跑。
import fs from 'node:fs';

const BOT_ID = 'session-899ec67e-995a-4ac5-a7d9-e234f76416d2';
const STATE_PATH = 'C:/Users/Administrator/.dsh/bot/state.json';
const CACHE_PATH = `C:/Users/Administrator/.dsh/storages/session_projcache/sessions/${BOT_ID}.json`;
const INSTRUCTIONS = [
  '你只做 PII 与契约预审：不写代码、不改文件、不查数据库、不执行命令、不调用工具、不签 PASS/REJECT。',
  '输入只接受脱敏审稿包；一旦发现未脱敏的个人信息、密钥或客户数据，立即停止，只回复“需要脱敏”。',
  '输出只包含 finding_id、severity、sourceSection、evidence、question、acceptance 六项。',
].join('\n');

const state = JSON.parse(fs.readFileSync(STATE_PATH, 'utf8'));
const bot = state.bots[BOT_ID];
if (!bot) throw new Error(`Bot 不存在: ${BOT_ID}`);
bot.role = 'GPT审稿';
bot.permission = 'read-only';
bot.instructions = INSTRUCTIONS;
if (!state.sessionModelSelections) state.sessionModelSelections = {};
state.sessionModelSelections[BOT_ID] = {
  requested: { provider: 'openai-codex', model: 'gpt-6.2-sol', reasoningEffort: 'high' },
  resolved: { provider: 'openai-codex', model: 'gpt-6.2-sol', reasoningEffort: 'high' },
};
fs.writeFileSync(STATE_PATH, JSON.stringify(state, null, 2), 'utf8');

const cache = JSON.parse(fs.readFileSync(CACHE_PATH, 'utf8'));
const rows = cache.record.rows;
if (rows.sandboxMode) rows.sandboxMode.val = 'read-only';
if (rows.permissions) {
  rows.permissions.val.preset = 'read-only';
  rows.permissions.val.sandbox = 'read-only';
  rows.permissions.val.seeded = true;
}
fs.writeFileSync(CACHE_PATH, JSON.stringify(cache, null, 2), 'utf8');

console.log(JSON.stringify({
  botId: BOT_ID,
  permission: bot.permission,
  instructionsLength: bot.instructions.length,
  model: state.sessionModelSelections[BOT_ID].resolved,
  sandboxMode: rows.sandboxMode?.val,
  permissionPreset: rows.permissions?.val?.preset,
}, null, 2));
