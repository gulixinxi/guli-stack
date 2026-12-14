#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const REPO = 'D:\\guli\\projects\\book-wholesale';
const SERVER = path.join(REPO, 'book-server');
const LIB = 'D:\\guli\\projects\\guli-factory\\docs\\projects\\LIBRETAIL';
const OPS = 'D:\\guli\\projects\\guli-factory\\docs\\projects\\DSH-OPS';
const checks = [];
const check = (id, ok, detail = '') => checks.push({ id, ok: Boolean(ok), detail });
const read = (p) => fs.readFileSync(p, 'utf8').replace(/^\uFEFF/, '').replace(/\r\n/g, '\n');
const exists = (p) => fs.existsSync(p);
const git = (args) => execFileSync('git', ['-C', REPO, ...args], { encoding: 'utf8' }).trim();

const schema = path.join(SERVER, 'prisma', 'schema.prisma');
const migration = path.join(SERVER, 'prisma', 'migrations', '20261127100000_add_organization_inventory_pool', 'migration.sql');
const receiptService = path.join(SERVER, 'src', 'purchase-receipts', 'purchase-receipts.service.ts');
const inventoryService = path.join(SERVER, 'src', 'inventory', 'inventory.service.ts');
const inventoryController = path.join(SERVER, 'src', 'inventory', 'inventory.controller.ts');
const inventoryModule = path.join(SERVER, 'src', 'inventory', 'inventory.module.ts');
const appModule = path.join(SERVER, 'src', 'app.module.ts');
const design = path.join(LIB, 'INVENTORY-POOL-DESIGN.md');
const backfillScript = 'D:\\guli\\projects\\guli-factory\\scripts\\backfill-inventory-pools.js';
const backfillBefore = path.join(LIB, 'INVENTORY-BACKFILL-BEFORE.json');
const backfill = path.join(LIB, 'INVENTORY-BACKFILL.json');
const testScript = 'D:\\guli\\projects\\guli-factory\\scripts\\test-inventory.js';
const testResult = path.join(LIB, 'INVENTORY-TEST.json');
const dbVerify = path.join(LIB, 'INVENTORY-DB-VERIFY.json');
const rollback = path.join(SERVER, 'prisma', 'rollback', '20261127-INVENTORY-rollback.sql');

for (const p of [schema, migration, receiptService, inventoryService, inventoryController, inventoryModule, appModule, design, backfillScript, backfillBefore, backfill, testScript, testResult, dbVerify, rollback]) {
  check(`exists:${path.basename(p)}`, exists(p), p);
}

const schemaText = read(schema);
const migrationText = read(migration);
const receiptText = read(receiptService);
const inventoryText = read(inventoryService);
const appText = read(appModule);
const backfillData = JSON.parse(read(backfill));
const testData = JSON.parse(read(testResult));
const db = JSON.parse(read(dbVerify));

check('schema_organization', schemaText.includes('model Organization') && schemaText.includes('@@map("organization")'), 'Organization');
check('schema_inventory_pool', schemaText.includes('model InventoryPool') && schemaText.includes('@@map("inventory_pool")') && schemaText.includes('poolKey'), 'InventoryPool');
check('schema_stock_movement', schemaText.includes('model StockMovement') && schemaText.includes('@@map("stock_movement")') && schemaText.includes('idempotencyKey'), 'StockMovement');
check('schema_pool_unique', schemaText.includes('uq_inventory_pool_pool_key'), 'pool_key unique');
check('schema_movement_unique', schemaText.includes('uq_stock_movement_idempotency_key'), 'idempotency unique');
check('migration_three_tables', ['organization', 'inventory_pool', 'stock_movement'].every((t) => migrationText.includes(`CREATE TABLE \`${t}\``)), 'tables');
check('migration_org_seed', migrationText.includes('ORG-LIB-001') && migrationText.includes('ORG-RETAIL-001'), 'seed orgs');
check('receipt_upsert_pool', receiptText.includes('tx.inventoryPool.upsert') && receiptText.includes('poolKey'), 'receipt pool upsert');
check('receipt_movement', receiptText.includes('tx.stockMovement.create') && receiptText.includes('PURCHASE_RECEIPT'), 'receipt movement');
check('receipt_library_batch_pool', receiptText.includes("'LIB_BATCH'") && receiptText.includes("'RETAIL'"), 'pool types');
check('inventory_outbound_guard', inventoryText.includes('批次余额不足') && inventoryText.includes('updateMany'), 'outbound guard');
check('inventory_idempotent', inventoryText.includes('idempotent: true') && inventoryText.includes('idempotencyKey'), 'outbound idempotency');
check('app_registers_inventory', appText.includes('InventoryModule'), 'app module');
check('rollback_drops_new_tables', ['stock_movement', 'inventory_pool', 'organization'].every((t) => read(rollback).includes(`DROP TABLE IF EXISTS \`${t}\``)), 'rollback');

check('backfill_pass', backfillData.status === 'INVENTORY_BACKFILL_PASS', backfillData.status);
check('backfill_totals', backfillData.bookStockTotal === 9 && backfillData.poolBalanceTotal === 9 && backfillData.difference === 0, `${backfillData.bookStockTotal}/${backfillData.poolBalanceTotal}/${backfillData.difference}`);
check('test_pass', testData.status === 'INVENTORY_TEST_PASS', testData.status);
check('test_inbound_outbound', testData.inboundQty === 5 && testData.outboundQty === 2 && testData.balanceQty === 3, `${testData.inboundQty}/${testData.outboundQty}/${testData.balanceQty}`);
check('test_idempotent', testData.idempotentSecondCall === true, String(testData.idempotentSecondCall));
check('test_reject_insufficient', testData.insufficientRejected === true, String(testData.insufficientRejected));
check('test_book_stock_delta', testData.bookStockDelta === 3, String(testData.bookStockDelta));

check('db_new_tables', db.rows?.organization === 2 && db.rows?.inventory_pool === 2 && db.rows?.stock_movement === 2, JSON.stringify(db.rows || {}));
check('db_columns', db.table?.organization?.length === 8 && db.table?.inventory_pool?.length === 10 && db.table?.stock_movement?.length === 8, `${db.table?.organization?.length}/${db.table?.inventory_pool?.length}/${db.table?.stock_movement?.length}`);
check('db_totals', db.totals?.pool_minus_book === 0 && db.totals?.movement_minus_pool === 0, JSON.stringify(db.totals || {}));
check('db_migrations', db.migrations?.length === 5, String(db.migrations?.length));

check('git_main', git(['rev-parse', '--abbrev-ref', 'HEAD']) === 'main', git(['rev-parse', '--abbrev-ref', 'HEAD']));
check('git_seven_commits', git(['rev-list', '--count', 'HEAD']) === '7', git(['rev-list', '--count', 'HEAD']));
check('git_clean', git(['status', '--porcelain']) === '', git(['status', '--porcelain']));
check('git_head_inventory', /inventory/i.test(git(['log', '-1', '--format=%s'])), git(['log', '-1', '--format=%s']));

const failed = checks.filter((c) => !c.ok);
const status = failed.length ? 'INVENTORY_CHECK_FAILED' : 'INVENTORY_READY';
const payload = {
  status,
  record_id: 'BOOK-WHOLESALE-INVENTORY-20261127',
  scope: 'organization_inventory_pool_stock_movement_receipt_inbound_batch_outbound',
  checked_at: '2026-11-27T09:05:00+08:00',
  checks: checks.length,
  passed: checks.length - failed.length,
  failed,
  git: {
    commit: git(['rev-parse', 'HEAD']),
    branch: git(['rev-parse', '--abbrev-ref', 'HEAD']),
    commits: Number(git(['rev-list', '--count', 'HEAD'])),
  },
  backfill: backfillData,
  test: testData,
  database: db,
  known_not_done: [
    '销售订单、订单分配和自动批次选择未做',
    '零售出库未做',
    '库存预占和释放未做',
    'D3 书目适配器骨架未做',
  ],
  evidence: { design, migration, receiptService, inventoryService, inventoryController, backfill, testResult, dbVerify },
};
fs.writeFileSync(path.join(OPS, 'INVENTORY-ACCEPTANCE.json'), JSON.stringify(payload, null, 2) + '\n', 'utf8');
fs.writeFileSync(path.join(OPS, 'INVENTORY-ACCEPTANCE.md'), [
  '# book-wholesale 库存池验收',
  '',
  `- 状态：${status}`,
  `- 通过：${payload.passed}/${payload.checks}`,
  `- Git：${payload.git.branch} ${payload.git.commit}`,
  `- 组织：${db.rows.organization} 个；库存池：${db.rows.inventory_pool} 个；流水：${db.rows.stock_movement} 条`,
  `- 回填：${backfillData.status}，book=${backfillData.bookStockTotal} / pool=${backfillData.poolBalanceTotal}，差异 ${backfillData.difference}`,
  `- 收货入池 + 出库：${testData.status}，入 ${testData.inboundQty} / 出 ${testData.outboundQty} / 余 ${testData.balanceQty}`,
  `- 幂等：${testData.idempotentSecondCall}；余额不足拒绝：${testData.insufficientRejected}`,
  `- 未完成：${payload.known_not_done.join('；')}`,
  '',
].join('\n'), 'utf8');
console.log(JSON.stringify({ status, checks: payload.checks, passed: payload.passed, failed }, null, 2));
process.exit(failed.length ? 1 : 0);
