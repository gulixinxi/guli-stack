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
const salesMigration = path.join(SERVER, 'prisma', 'migrations', '20261127103000_add_sales_allocation', 'migration.sql');
const marcMigration = path.join(SERVER, 'prisma', 'migrations', '20261127104000_add_marc_record', 'migration.sql');
const salesService = path.join(SERVER, 'src', 'sales-orders', 'sales-orders.service.ts');
const salesController = path.join(SERVER, 'src', 'sales-orders', 'sales-orders.controller.ts');
const salesModule = path.join(SERVER, 'src', 'sales-orders', 'sales-orders.module.ts');
const marcService = path.join(SERVER, 'src', 'bibliography', 'bibliography.service.ts');
const marcController = path.join(SERVER, 'src', 'bibliography', 'bibliography.controller.ts');
const marcModule = path.join(SERVER, 'src', 'bibliography', 'bibliography.module.ts');
const appModule = path.join(SERVER, 'src', 'app.module.ts');
const rollback = path.join(SERVER, 'prisma', 'rollback', '20261127-D3-SALES-rollback.sql');
const design = path.join(LIB, 'D3-SALES-IMPLEMENTATION.md');
const marcTest = path.join(LIB, 'D3-MARC-SAMPLE.json');
const salesTest = path.join(LIB, 'SALES-ALLOCATION-TEST.json');
const dbVerify = path.join(LIB, 'D3-SALES-DB-VERIFY.json');

for (const p of [schema, salesMigration, marcMigration, salesService, salesController, salesModule, marcService, marcController, marcModule, appModule, rollback, design, marcTest, salesTest, dbVerify]) {
  check(`exists:${path.basename(p)}`, exists(p), p);
}

const schemaText = read(schema);
const salesSql = read(salesMigration);
const marcSql = read(marcMigration);
const salesText = read(salesService);
const marcText = read(marcService);
const appText = read(appModule);
const rollbackText = read(rollback);
const marcData = JSON.parse(read(marcTest));
const salesData = JSON.parse(read(salesTest));
const db = JSON.parse(read(dbVerify));

check('schema_sales_order', schemaText.includes('model SalesOrder') && schemaText.includes('@@map("sales_order")'), 'SalesOrder');
check('schema_sales_line', schemaText.includes('model SalesOrderLine') && schemaText.includes('@@map("sales_order_line")'), 'SalesOrderLine');
check('schema_allocation', schemaText.includes('model InventoryAllocation') && schemaText.includes('@@map("inventory_allocation")'), 'InventoryAllocation');
check('schema_marc', schemaText.includes('model MarcRecord') && schemaText.includes('@@map("marc_record")'), 'MarcRecord');
check('schema_allocated_qty', schemaText.includes('allocatedQty') && schemaText.includes('@map("allocated_qty")'), 'allocated_qty');
check('migration_sales_tables', ['sales_order', 'sales_order_line', 'inventory_allocation'].every((t) => salesSql.includes(`CREATE TABLE \`${t}\``)), 'sales tables');
check('migration_allocated_qty', salesSql.includes('ADD COLUMN `allocated_qty`'), 'alter pool');
check('migration_marc_table', marcSql.includes('CREATE TABLE `marc_record`') && marcSql.includes('parsed_json'), 'marc table');
check('service_status_flow', ['draft', 'confirmed', 'allocated', 'shipped'].every((s) => salesText.includes(`'${s}'`)), 'status flow');
check('service_fifo', salesText.includes('createdAt: \'asc\'') && salesText.includes('allocatedQty'), 'FIFO allocation');
check('service_oversell_rollback', salesText.includes('库存不足') && salesText.includes('$transaction'), 'transaction guard');
check('service_ship_movement', salesText.includes('OUT:SALES:') && salesText.includes('SALES_ORDER'), 'ship movement');
check('service_release', salesText.includes('async release(') && salesText.includes("status: 'RELEASED'"), 'release');
check('service_cancel', salesText.includes('async cancel(') && salesText.includes("status: 'cancelled'"), 'cancel');
check('controller_release_cancel', read(salesController).includes(':id/release') && read(salesController).includes(':id/cancel'), 'endpoints');
check('marc_required_fields', ['title', 'author', 'isbn', 'publisher'].every((f) => marcText.includes(f)), 'required fields');
check('marc_sample_20', marcText.includes('length: 20') && marcText.includes("source: 'SAMPLE'"), 'sample 20');
check('app_registers', appText.includes('SalesOrdersModule') && appText.includes('BibliographyModule'), 'app');
check('rollback_d3_sales', ['inventory_allocation', 'sales_order_line', 'sales_order', 'marc_record', 'allocated_qty'].every((t) => rollbackText.includes(t)), 'rollback');

check('marc_test_pass', marcData.status === 'D3_MARC_SAMPLE_PASS', marcData.status);
check('marc_counts', marcData.total === 20 && marcData.ready === 18 && marcData.incomplete === 2, `${marcData.total}/${marcData.ready}/${marcData.incomplete}`);
check('marc_export', marcData.exported === 18, String(marcData.exported));
check('marc_missing', marcData.missingStatus === 'MARC_INCOMPLETE' && marcData.missingFields?.includes('isbn'), JSON.stringify(marcData.missingFields));
check('sales_test_pass', salesData.status === 'SALES_ALLOCATION_TEST_PASS', salesData.status);
check('sales_allocate', salesData.poolAfterAllocateBalance === 10 && salesData.poolAfterAllocateReserved === 6, `${salesData.poolAfterAllocateBalance}/${salesData.poolAfterAllocateReserved}`);
check('sales_ship', salesData.poolAfterShipBalance === 4 && salesData.poolAfterShipReserved === 0, `${salesData.poolAfterShipBalance}/${salesData.poolAfterShipReserved}`);
check('sales_stock', salesData.bookStockDelta === 4 && salesData.movementQty === -6, `${salesData.bookStockDelta}/${salesData.movementQty}`);
check('sales_oversell', salesData.oversellRejected === true && salesData.oversellLeftAllocations === 0, `${salesData.oversellRejected}/${salesData.oversellLeftAllocations}`);
check('sales_release', salesData.releaseStatus === 'confirmed' && salesData.releaseQty === 4 && salesData.poolAfterReleaseReserved === 6, `${salesData.releaseStatus}/${salesData.releaseQty}/${salesData.poolAfterReleaseReserved}`);
check('sales_cancel', salesData.cancelStatus === 'cancelled' && salesData.cancelReleasedQty === 4 && salesData.poolAfterCancelReserved === 6, `${salesData.cancelStatus}/${salesData.cancelReleasedQty}/${salesData.poolAfterCancelReserved}`);
check('sales_cancel_no_movement', salesData.cancelMovements === 0, String(salesData.cancelMovements));
check('sales_shipped_cancel_guard', salesData.shippedCancelRejected === true, String(salesData.shippedCancelRejected));

check('db_counts', db.business_table_count === 32 && db.business_column_count === 371 && db.foreign_key_count === 56, `${db.business_table_count}/${db.business_column_count}/${db.foreign_key_count}`);
check('db_rows', db.rows?.sales_order === 0 && db.rows?.sales_order_line === 0 && db.rows?.inventory_allocation === 0 && db.rows?.marc_record === 20, JSON.stringify(db.rows || {}));
const marcReady = db.marc_status?.find((x) => x.status === 'READY')?.total;
const marcIncomplete = db.marc_status?.find((x) => x.status === 'MARC_INCOMPLETE')?.total;
check('db_marc_status', marcReady === 18 && marcIncomplete === 2, `${marcReady}/${marcIncomplete}`);
check('db_totals', db.totals?.pool_minus_book === 0 && db.totals?.movement_minus_pool === 0, JSON.stringify(db.totals || {}));
check('db_migrations', db.migrations?.length === 7, String(db.migrations?.length));

check('git_main', git(['rev-parse', '--abbrev-ref', 'HEAD']) === 'main', git(['rev-parse', '--abbrev-ref', 'HEAD']));
check('git_ten_commits', git(['rev-list', '--count', 'HEAD']) === '10', git(['rev-list', '--count', 'HEAD']));
check('git_clean', git(['status', '--porcelain']) === '', git(['status', '--porcelain']));
check('git_feature_commit', git(['log', '-2', '--format=%s']).includes('release and cancel'), git(['log', '-2', '--format=%s']));

const failed = checks.filter((c) => !c.ok);
const status = failed.length ? 'D3_SALES_CHECK_FAILED' : 'D3_SALES_READY';
const payload = {
  status,
  record_id: 'BOOK-WHOLESALE-D3-SALES-20261127',
  scope: 'marc_sample_skeleton_sales_order_allocation_release_cancel_shipment',
  checked_at: '2026-11-27T09:34:23+08:00',
  checks: checks.length,
  passed: checks.length - failed.length,
  failed,
  git: {
    commit: git(['rev-parse', 'HEAD']),
    branch: git(['rev-parse', '--abbrev-ref', 'HEAD']),
    commits: Number(git(['rev-list', '--count', 'HEAD'])),
  },
  marc: marcData,
  sales: salesData,
  database: db,
  known_not_done: [
    '真实 MARC21/CNMARC 来源和完整字段解析未做',
    '库存预占过期未做',
    '零售出库未做',
    '权限隔离和跨组织校验未做',
  ],
  evidence: { design, sales_migration: salesMigration, marc_migration: marcMigration, rollback, marcTest, salesTest, dbVerify },
};
fs.writeFileSync(path.join(OPS, 'D3-SALES-ACCEPTANCE.json'), JSON.stringify(payload, null, 2) + '\n', 'utf8');
fs.writeFileSync(path.join(OPS, 'D3-SALES-ACCEPTANCE.md'), [
  '# book-wholesale D3 与销售分配验收',
  '',
  `- 状态：${status}`,
  `- 通过：${payload.passed}/${payload.checks}`,
  `- Git：${payload.git.branch} ${payload.git.commit}`,
  `- 数据库：${db.business_table_count} 表 / ${db.business_column_count} 字段 / ${db.foreign_key_count} 外键`,
  `- D3 样例：${marcData.status}，20 条（18 READY / 2 MARC_INCOMPLETE），导出 ${marcData.exported}`,
  `- 销售链路：${salesData.status}，分配 6 / 出库 6 / 池余 4`,
  `- 释放/取消：${salesData.releaseStatus} / ${salesData.cancelStatus}；取消释放 ${salesData.cancelReleasedQty} 件，未写负向流水`,
  `- 已出库取消拒绝：${salesData.shippedCancelRejected}`,
  `- 超卖：${salesData.oversellRejected}；半分配：${salesData.oversellLeftAllocations}`,
  `- 未完成：${payload.known_not_done.join('；')}`,
  '',
].join('\n'), 'utf8');
console.log(JSON.stringify({ status, checks: payload.checks, passed: payload.passed, failed }, null, 2));
process.exit(failed.length ? 1 : 0);
