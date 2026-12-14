#!/usr/bin/env node
// 发送 GPT 审稿包前的硬门：只读开关文件，开关一响就不允许发新请求。
// 不调用模型、不改 Bot；退出码 0=允许，1=禁止，2=开关缺失。
import fs from 'node:fs';
import path from 'node:path';

const DEFAULT_SWITCH = 'D:/guli/projects/guli-factory/docs/projects/DSH-OPS/gpt-kill-switch.json';
const args = process.argv.slice(2);
const arg = (name, fallback) => {
  const hit = args.find((v) => v.startsWith(`${name}=`));
  return hit ? hit.slice(name.length + 1) : fallback;
};
const switchPath = arg('--switch', DEFAULT_SWITCH);
if (!fs.existsSync(switchPath)) {
  process.stderr.write(`GPT_PREFLIGHT_NO_SWITCH ${switchPath}\n`);
  process.exit(2);
}
const state = JSON.parse(fs.readFileSync(switchPath, 'utf8'));
const blocked = state.block_new_requests === true || state.status === 'TRIPPED';
process.stdout.write(`${JSON.stringify({
  status: blocked ? 'GPT_PREFLIGHT_BLOCKED' : 'GPT_PREFLIGHT_OK',
  switch: path.resolve(switchPath),
  switch_status: state.status,
  reason: state.reason,
  evaluated_at: state.evaluated_at,
}, null, 2)}\n`);
process.exit(blocked ? 1 : 0);
