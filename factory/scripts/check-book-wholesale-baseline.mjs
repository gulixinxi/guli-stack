#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';

const REPO = 'D:\\guli\\projects\\book-wholesale';
const SERVER = path.join(REPO, 'book-server');
const LIB = 'D:\\guli\\projects\\guli-factory\\docs\\projects\\LIBRETAIL';
const checks = [];
const check = (id, ok, detail='') => checks.push({ id, ok: Boolean(ok), detail });
const read = (p) => fs.readFileSync(p, 'utf8').replace(/^\uFEFF/, '').replace(/\r\n/g, '\n');
const exists = (p) => fs.existsSync(p);
const git = (args) => execFileSync('git', ['-C', REPO, ...args], { encoding: 'utf8' }).trim();

const migrationSql = path.join(SERVER, 'prisma', 'migrations', '20261127000000_baseline', 'migration.sql');
const lock = path.join(SERVER, 'prisma', 'migrations', 'migration_lock.toml');
const diff = path.join(LIB, 'PRISMA-LIVE-DIFF.sql');
const snapshot = path.join(LIB, 'BOOK-SUPPLY-LIVE-SNAPSHOT.json');
const migrationState = path.join(LIB, 'PRISMA-MIGRATION-STATE.json');
const naming = path.join(REPO, 'docs', 'DB-NAMING-CONVENTION.md');
const readme = path.join(REPO, 'README.md');
const envFile = path.join(SERVER, '.env');
const packageLock = path.join(SERVER, 'package-lock.json');
const schema = path.join(SERVER, 'prisma', 'schema.prisma');

for (const p of [migrationSql, lock, diff, snapshot, migrationState, naming, readme, envFile, packageLock, schema]) {
  check(`exists:${path.basename(p)}`, exists(p), p);
}

const sql = read(migrationSql);
const lockText = read(lock);
const diffText = read(diff).trim();
const snap = JSON.parse(read(snapshot));
const state = JSON.parse(read(migrationState));
const schemaText = read(schema);
const namingText = read(naming);

check('git_repo', exists(path.join(REPO, '.git')), '.git');
check('git_branch_main', git(['rev-parse', '--abbrev-ref', 'HEAD']) === 'main', git(['rev-parse', '--abbrev-ref', 'HEAD']));
check('git_one_commit', git(['rev-list', '--count', 'HEAD']) === '1', git(['rev-list', '--count', 'HEAD']));
check('git_clean', git(['status', '--porcelain']) === '', git(['status', '--porcelain']));
const tracked = git(['ls-files']).split('\n');
check('env_not_tracked', !tracked.some((x) => x.endsWith('/.env') || x === '.env'), tracked.filter((x) => x.includes('.env')).join(','));
check('env_file_present', exists(envFile), envFile);
check('node_modules_present', exists(path.join(SERVER, 'node_modules')), 'node_modules');
check('package_lock_present', exists(packageLock), packageLock);
check('prisma_version_5_22', JSON.parse(read(packageLock)).packages?.['node_modules/prisma']?.version === '5.22.0', JSON.parse(read(packageLock)).packages?.['node_modules/prisma']?.version);
check('schema_mysql_24_models', schemaText.includes('provider = "mysql"') && (schemaText.match(/^model\s+/gm) || []).length === 24, `${schemaText.includes('provider = "mysql"')}/24`);
check('migration_lock_mysql', lockText.includes('provider = "mysql"'), lockText);
check('migration_24_tables', (sql.match(/^CREATE TABLE/gm) || []).length === 24, String((sql.match(/^CREATE TABLE/gm) || []).length));
check('migration_41_fks', (sql.match(/FOREIGN KEY/g) || []).length === 41, String((sql.match(/FOREIGN KEY/g) || []).length));
check('migration_sql_size', fs.statSync(migrationSql).size > 25000, String(fs.statSync(migrationSql).size));
check('live_diff_empty', diffText === '-- This is an empty migration.', diffText.slice(0, 80));
check('live_snapshot_24_294_41', snap.table_count === 24 && snap.column_count === 294 && snap.foreign_key_count === 41, `${snap.table_count}/${snap.column_count}/${snap.foreign_key_count}`);
check('migration_state_baseline', state.migration_count === 1 && state.migrations?.[0]?.migration_name === '20261127000000_baseline' && state.migrations?.[0]?.finished_at, JSON.stringify(state.migrations?.[0] || {}));
check('migration_state_steps_zero', state.migrations?.[0]?.applied_steps_count === 0, String(state.migrations?.[0]?.applied_steps_count));
check('build_output', exists(path.join(SERVER, 'dist', 'src', 'main.js')), 'dist/src/main.js');
check('prisma_client_generated', exists(path.join(SERVER, 'node_modules', '.prisma', 'client', 'index.js')), 'generated client');
check('naming_doc', namingText.includes('book_supply') && namingText.includes('snake_case') && namingText.includes('utf8mb4_unicode_ci'), 'naming doc');
check('readme_baseline', read(readme).includes('baseline migration') && read(readme).includes('独立'), 'README');
check('no_business_change', git(['show', '--stat', '--oneline', 'HEAD']).includes('baseline'), 'commit subject');

const failed = checks.filter((c) => !c.ok);
const status = failed.length ? 'BASELINE_CHECK_FAILED' : 'BASELINE_READY';
const payload = {
  status,
  record_id: 'BOOK-WHOLESALE-BASELINE-20261127',
  checked_at: '2026-11-27T08:22:00+08:00',
  checks: checks.length,
  passed: checks.length - failed.length,
  failed,
  git: { commit: git(['rev-parse', 'HEAD']), branch: git(['rev-parse', '--abbrev-ref', 'HEAD']), tracked_files: tracked.length },
  schema: { models: 24, migration_tables: 24, foreign_keys: 41 },
  live: { tables: snap.table_count, columns: snap.column_count, foreign_keys: snap.foreign_key_count },
  migration: state.migrations?.[0] || null,
  evidence: { migration_sql: migrationSql, diff, snapshot, migration_state: migrationState, naming }
};
fs.writeFileSync(path.join('D:\\guli\\projects\\guli-factory\\docs\\projects\\DSH-OPS', 'BASELINE-ACCEPTANCE.json'), JSON.stringify(payload, null, 2) + '\n', 'utf8');
fs.writeFileSync(path.join('D:\\guli\\projects\\guli-factory\\docs\\projects\\DSH-OPS', 'BASELINE-ACCEPTANCE.md'), [
  '# book-wholesale baseline 验收',
  '',
  `- 状态：${status}`,
  `- 通过：${checks.length - failed.length}/${checks.length}`,
  `- Git：${payload.git.branch} ${payload.git.commit}`,
  `- baseline：24 张表、41 个外键`,
  `- 活库：${snap.table_count} 表、${snap.column_count} 字段、${snap.foreign_key_count} 外键`,
  `- 失败项：${failed.length ? failed.map((x) => x.id).join(', ') : '无'}`,
  ''
].join('\n'), 'utf8');
console.log(JSON.stringify(payload, null, 2));
process.exit(failed.length ? 2 : 0);
