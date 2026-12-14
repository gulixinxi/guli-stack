#!/usr/bin/env node
// Step 06 预检门：只读检查插件版本、profile 激活、诊断日志与证据文件，不读取任何凭据值。
// 退出码：0=插件已挂载，可进入 OAuth；2=插件未挂载；1=文档/证据缺失或哈希不符。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = 'D:/guli/projects/guli-factory/docs/projects/DSH-OPS';
const DSH_PKG = 'C:/Users/Administrator/AppData/Local/Temp/dsh-asar-20261127/package.json';
const PROFILE_PKG = 'C:/Users/Administrator/.dsh/profiles/desktop/package.json';
const PLUGIN_PKG = 'C:/Users/Administrator/.dsh/profiles/desktop/node_modules/dsh-codex-subscription/package.json';
const DIAG = 'C:/Users/Administrator/.dsh/state/codex-subscription/diagnostic-log.jsonl';
const SHOT = path.join(ROOT, 'evidence/STEP-06-models-no-chatgpt.png');
const SHOT_SHA = '8EC527CE6A446050F82892F2E8950E428E8E9279E6F379CEDC95CBF4548F42B1';

function readJson(p) { return JSON.parse(fs.readFileSync(p, 'utf8')); }
function sha256(p) { return crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex').toUpperCase(); }
function parts(v) {
  const m = String(v).trim().match(/^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?$/);
  if (!m) return null;
  return { nums: [+m[1], +m[2], +m[3]], pre: m[4] || '' };
}
function cmp(a, b) {
  const A = parts(a), B = parts(b);
  if (!A || !B) return NaN;
  for (let i = 0; i < 3; i++) if (A.nums[i] !== B.nums[i]) return A.nums[i] - B.nums[i];
  if (A.pre === B.pre) return 0;
  if (!A.pre) return 1;
  if (!B.pre) return -1;
  return A.pre.localeCompare(B.pre, 'en', { numeric: true });
}
function allows(engines, version) {
  if (!engines) return false;
  return String(engines).split('||').map(s => s.trim()).some(token => {
    if (token === version) return true;
    const ge = token.match(/^>=\s*([^\s]+)\s+<\s*([^\s]+)$/);
    if (ge) return cmp(version, ge[1]) >= 0 && cmp(version, ge[2]) < 0;
    return false;
  });
}

const fails = [];
for (const p of [DSH_PKG, PROFILE_PKG, PLUGIN_PKG, DIAG, SHOT,
  path.join(ROOT, 'STEP-06-PREFLIGHT.md'), path.join(ROOT, 'GPT-REVIEW-GUARD.md')]) {
  if (!fs.existsSync(p)) fails.push(`missing: ${p}`);
}

let dsh = {}, profile = {}, plugin = {}, diag = [];
if (fails.length === 0) {
  dsh = readJson(DSH_PKG);
  profile = readJson(PROFILE_PKG);
  plugin = readJson(PLUGIN_PKG);
  diag = fs.readFileSync(DIAG, 'utf8').trim().split('\n').filter(Boolean).map(l => JSON.parse(l));
  if (sha256(SHOT) !== SHOT_SHA) fails.push(`screenshot sha mismatch: ${sha256(SHOT)}`);
  const deps = profile.dependencies || {};
  const bundles = profile.dsh?.profile?.bundles || [];
  if (deps['dsh-codex-subscription'] !== '3.2.31') fails.push('profile dependency is not dsh-codex-subscription@3.2.31');
  if (!bundles.includes('dsh-codex-subscription')) fails.push('profile bundles missing dsh-codex-subscription');
  if (bundles.includes('dsh-chatgpt-plan')) fails.push('old dsh-chatgpt-plan bundle still active');
  if (!diag.some(e => e.message === 'loaded 3.2.31' && String(e.detail).includes(dsh.version))) {
    fails.push(`diagnostic log has no "loaded 3.2.31" for ${dsh.version}`);
  }
  const guard = fs.readFileSync(path.join(ROOT, 'GPT-REVIEW-GUARD.md'), 'utf8');
  if (!guard.includes('dsh-codex-subscription') || !guard.includes('草案，未生效')) fails.push('guard missing new plugin or draft state');
}

if (fails.length) {
  console.error(JSON.stringify({ status: 'FAIL', fails }, null, 2));
  process.exit(1);
}

const versionOk = allows(plugin.engines?.dsh, dsh.version);
console.log(JSON.stringify({
  status: versionOk ? 'READY_FOR_AUTH' : 'BLOCKED_PROVIDER',
  dsh: { name: dsh.name, version: dsh.version },
  plugin: { name: plugin.name, version: plugin.version, enginesDsh: plugin.engines?.dsh },
  profile: { bundleActive: true, oldBundleActive: false },
  diagnostics: { loaded: true, entries: diag.length },
  screenshotSha256: SHOT_SHA,
  docChecks: 'ok'
}, null, 2));
process.exit(versionOk ? 0 : 2);
