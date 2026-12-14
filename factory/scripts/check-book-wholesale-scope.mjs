#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = 'D:\\guli\\projects\\guli-factory';
const LIB = path.join(ROOT, 'docs', 'projects', 'LIBRETAIL');
const OPS = path.join(ROOT, 'docs', 'projects', 'DSH-OPS');
const BW = 'D:\\guli\\projects\\book-wholesale';
const TARGET = path.join(LIB, 'BOOK-WHOLESALE-TARGET.json');
const TARGET_MD = path.join(LIB, 'BOOK-WHOLESALE-TARGET.md');
const PRD = path.join(LIB, 'PRD-PILOT-01.md');
const DECLOG = 'C:\\Users\\Administrator\\Doubao\\chats\\2026-11-24\\new-chat-1\\DECISION_LOG.md';
const PLAN = path.join(OPS, 'PLAN-DSH-OPS-01.md');
const PACKAGE = path.join(BW, 'book-server', 'package.json');
const SCHEMA = path.join(BW, 'book-server', 'prisma', 'schema.prisma');
const ENV = path.join(BW, 'book-server', '.env');
const GULI_README = 'D:\\guli\\projects\\guli-platform\\README.md';

const checks = [];
const check = (id, ok, detail='') => checks.push({id, ok:Boolean(ok), detail});
const read = (p) => fs.readFileSync(p, 'utf8').replace(/^\uFEFF/, '').replace(/\r\n/g, '\n');
const sha = (buf) => crypto.createHash('sha256').update(buf).digest('hex').toUpperCase();
for (const p of [TARGET, TARGET_MD, PRD, DECLOG, PLAN, PACKAGE, SCHEMA, ENV, GULI_README]) check(`exists:${path.basename(p)}`, fs.existsSync(p), p);

const d = JSON.parse(read(TARGET));
const md = read(TARGET_MD);
const pkg = JSON.parse(read(PACKAGE));
const schema = read(SCHEMA);
const prd = read(PRD);
const dec = read(DECLOG);
const plan = read(PLAN);
const envLine = read(ENV).split('\n').find((x) => x.trim().startsWith('DATABASE_URL=')) || '';
const dbUrl = envLine.slice(envLine.indexOf('=') + 1).trim().replace(/^"|"$/g, '');
let db = null;
try { db = new URL(dbUrl); } catch {}

check('record_id', d.record_id === 'TARGET-BOOK-WHOLESALE-20261127', d.record_id);
check('status_expected', d.status === 'TARGET_CONFIRMED_BASELINE_NOT_READY', d.status);
check('owner_decision', d.decidedBy === 'Owner' && d.decidedAt === '2026-11-27T06:58:21+08:00', `${d.decidedBy}/${d.decidedAt}`);
check('target_path', d.target?.path === BW, d.target?.path);
check('target_kind', d.target?.kind === '独立图书供应链平台', d.target?.kind);
check('target_package', pkg.name === 'book-supply-platform-backend' && d.target?.package_name === pkg.name, pkg.name);
check('target_schema_mysql', /provider\s*=\s*"mysql"/.test(schema), 'provider not mysql');
check('target_models_24', (schema.match(/^model\s+/gm) || []).length === 24, String((schema.match(/^model\s+/gm) || []).length));
check('target_no_git', !fs.existsSync(path.join(BW, '.git')), 'has .git');
check('target_no_migrations', !fs.existsSync(path.join(BW, 'book-server', 'prisma', 'migrations')), 'has migrations');
check('target_no_node_modules', !fs.existsSync(path.join(BW, 'book-server', 'node_modules')), 'has node_modules');
check('db_mysql_host_port_name', db && db.protocol === 'mysql:' && db.hostname === '192.168.2.228' && db.port === '63307' && db.pathname === '/book_supply', db ? `${db.protocol}//${db.hostname}:${db.port}${db.pathname}` : 'parse failed');
check('db_not_postgres', d.database?.engine === 'MySQL' && d.database?.port === 63307, JSON.stringify(d.database));
check('db_reachable_false', d.database?.reachable === false, String(d.database?.reachable));
check('prd_fact_source_book_wholesale', prd.includes('`book-wholesale` 现状核对') && prd.includes('状态：`DRAFT_FOR_GPT_REVIEW`'), 'PRD fact source/status');
check('prd_body_hash_unchanged', prd.length > 0 && sha(fs.readFileSync(PRD).subarray(0, 10191)) === 'D362D419A0547B99CB05C6D0D7C05F77060C67AE08A64B6F890E4EE533FF0452', sha(fs.readFileSync(PRD).subarray(0, 10191)));
check('gulierp_is_dotnet', read(GULI_README).includes('GuliERP-Next') && read(GULI_README).includes('.NET 10') && read(GULI_README).includes('PostgreSQL'), 'GULIERP README');
check('md_excludes_gulierp', md.includes('不并入 GULIERP') && md.includes('不用数据库') && md.includes('NAS 上的 PostgreSQL'), 'MD exclusion');
check('dec049_present', dec.includes('DEC-049 架构归属：继续独立 book-wholesale'), 'DEC-049 missing');
check('plan_target_note', plan.includes('目标=独立 book-wholesale') && plan.includes('BOOK-WHOLESALE-TARGET.md'), 'plan note missing');

const failed = checks.filter((x) => !x.ok);
const status = failed.length ? 'TARGET_SCOPE_FAILED' : 'TARGET_CONFIRMED_BASELINE_NOT_READY';
const result = {
  status,
  record_id: d.record_id,
  target: d.target,
  database: { engine: d.database?.engine, host: d.database?.host, port: d.database?.port, database: d.database?.database, reachable: d.database?.reachable },
  baseline: d.baseline,
  checks: checks.length,
  passed: checks.length - failed.length,
  failed,
  generated_at: new Date().toISOString(),
  evidence: { target_json: TARGET, target_md: TARGET_MD, prd: PRD, decision_log: DECLOG, plan: PLAN, package: PACKAGE, schema: SCHEMA, env: ENV }
};
fs.writeFileSync(path.join(OPS, 'BOOK-WHOLESALE-SCOPE-ACCEPTANCE.json'), JSON.stringify(result, null, 2) + '\n', 'utf8');
console.log(JSON.stringify(result, null, 2));
process.exit(failed.length ? 2 : 0);
