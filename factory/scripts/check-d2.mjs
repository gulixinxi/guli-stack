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
const addMigration = path.join(SERVER, 'prisma', 'migrations', '20261127090000_add_purchase_order_type_batch_no', 'migration.sql');
const varcharMigration = path.join(SERVER, 'prisma', 'migrations', '20261127091500_alter_purchase_order_order_type_varchar', 'migration.sql');
const batchMigration = path.join(SERVER, 'prisma', 'migrations', '20261127094500_add_library_batch', 'migration.sql');
const rollback = path.join(SERVER, 'prisma', 'rollback', '20261127-D2-rollback.sql');
const enumFile = path.join(SERVER, 'src', 'purchase-orders', 'purchase-order-type.enum.ts');
const createPlanDto = path.join(SERVER, 'src', 'purchase-orders', 'dto', 'create-purchase-order.dto.ts');
const createDirectDto = path.join(SERVER, 'src', 'purchase-orders', 'dto', 'create-direct-order.dto.ts');
const updateDto = path.join(SERVER, 'src', 'purchase-orders', 'dto', 'update-purchase-order.dto.ts');
const queryDto = path.join(SERVER, 'src', 'purchase-orders', 'dto', 'query-purchase-order.dto.ts');
const service = path.join(SERVER, 'src', 'purchase-orders', 'purchase-orders.service.ts');
const receiptService = path.join(SERVER, 'src', 'purchase-receipts', 'purchase-receipts.service.ts');
const build = path.join(SERVER, 'dist', 'src', 'main.js');
const dbVerify = path.join(LIB, 'D2-DB-VERIFY.json');
const d2Doc = path.join(LIB, 'D2-IMPLEMENTATION.md');
const smoke = path.join(LIB, 'D2-BATCH-SMOKE.json');
const negative = path.join(LIB, 'D2-NEGATIVE.json');

for (const p of [schema, addMigration, varcharMigration, batchMigration, rollback, enumFile, createPlanDto, createDirectDto, updateDto, queryDto, service, receiptService, build, dbVerify, d2Doc, smoke, negative]) {
  check(`exists:${path.basename(p)}`, exists(p), p);
}

const schemaText = read(schema);
const addSql = read(addMigration);
const varcharSql = read(varcharMigration);
const batchSql = read(batchMigration);
const rollbackSql = read(rollback);
const enumText = read(enumFile);
const createPlanText = read(createPlanDto);
const createDirectText = read(createDirectDto);
const updateText = read(updateDto);
const queryText = read(queryDto);
const serviceText = read(service);
const receiptText = read(receiptService);
const db = JSON.parse(read(dbVerify));
const smokeData = JSON.parse(read(smoke));
const negativeData = JSON.parse(read(negative));
const tracked = git(['ls-files']).split('\n');

check('schema_order_type_string', schemaText.includes('orderType') && schemaText.includes('@map("order_type")') && schemaText.includes('@db.VarChar(32)'), 'orderType String @db.VarChar(32)');
check('schema_order_type_default', /orderType\s+String\s+@default\("LIBRARY"\)/.test(schemaText), 'default LIBRARY');
check('schema_batch_no_nullable', /batchNo\s+String\?\s+@map\("batch_no"\)\s+@db\.VarChar\(64\)/.test(schemaText), 'batchNo String?');
check('schema_batch_index', schemaText.includes('@@index([batchNo], map: "idx_purchase_order_batch_no")'), 'idx_purchase_order_batch_no');
check('schema_no_prisma_enum', !schemaText.includes('enum PurchaseOrderType'), 'no Prisma enum');
check('app_enum', enumText.includes("LIBRARY = 'LIBRARY'") && enumText.includes("RETAIL = 'RETAIL'"), 'app enum');
check('migration_add_columns', addSql.includes('ADD COLUMN `batch_no`') && addSql.includes('ADD COLUMN `order_type`'), 'add columns');
check('migration_add_index', addSql.includes('idx_purchase_order_batch_no'), 'add index');
check('migration_varchar', varcharSql.includes('VARCHAR(32)') && varcharSql.includes("DEFAULT 'LIBRARY'"), 'varchar conversion');
check('schema_library_batch_model', schemaText.includes('model LibraryBatch') && schemaText.includes('@@map("library_batch")'), 'LibraryBatch model');
check('schema_library_batch_relations', schemaText.includes('libraryBatches') && /libraryBatch\s+LibraryBatch\?/.test(schemaText), 'order/receipt relations');
check('migration_library_batch_table', batchSql.includes('CREATE TABLE `library_batch`') && batchSql.includes('uq_library_batch_receipt_id') && batchSql.includes('idx_library_batch_purchase_order_id'), 'library_batch table');
check('rollback_script', rollbackSql.includes('DROP INDEX') && rollbackSql.includes('DROP COLUMN `batch_no`') && rollbackSql.includes('DROP COLUMN `order_type`'), 'rollback');
check('dto_plan_batch', createPlanText.includes('batchNo') && createPlanText.includes('@MaxLength(64)'), 'plan batchNo');
check('dto_direct_type_batch', createDirectText.includes('orderType') && createDirectText.includes('batchNo'), 'direct orderType/batchNo');
check('dto_update_batch', updateText.includes('batchNo'), 'update batchNo');
check('dto_query_filters', queryText.includes('orderType') && queryText.includes('batchNo'), 'query filters');
check('service_select_fields', serviceText.includes('orderType: true') && serviceText.includes('batchNo: true'), 'PO_SELECT');
check('service_plan_force_library', serviceText.includes('orderType: PurchaseOrderType.LIBRARY'), 'plan force LIBRARY');
check('service_direct_default', serviceText.includes('dto.orderType ?? PurchaseOrderType.LIBRARY'), 'direct default');
check('service_update_batch', serviceText.includes('batchNo: dto.batchNo'), 'update batchNo');
check('receipt_service_creates_batch', receiptText.includes('tx.libraryBatch.create') && receiptText.includes('totalQty'), 'receipt confirm batch');
check('receipt_service_multi_batch', receiptText.includes('batchCount') && receiptText.includes('padStart(2, \'0\')'), 'multi-batch sequence');
check('receipt_service_retail_skip', receiptText.includes('PurchaseOrderType.LIBRARY'), 'library only');
check('receipt_service_rejects_invalid_type', receiptText.includes('Object.values(PurchaseOrderType).includes(orderType)') && receiptText.includes('采购单类型非法'), 'invalid orderType rejected');
check('build_output', exists(build), build);

check('db_two_columns', db.columns?.length === 2, String(db.columns?.length));
check('db_business_25_306_44', db.business_table_count === 25 && db.business_column_count === 306 && db.foreign_key_count === 44, `${db.business_table_count}/${db.business_column_count}/${db.foreign_key_count}`);
const orderCol = db.columns?.find((c) => c.COLUMN_NAME === 'order_type');
const batchCol = db.columns?.find((c) => c.COLUMN_NAME === 'batch_no');
check('db_order_type_varchar_default', orderCol?.COLUMN_TYPE === 'varchar(32)' && orderCol?.IS_NULLABLE === 'NO' && orderCol?.COLUMN_DEFAULT === 'LIBRARY', JSON.stringify(orderCol || {}));
check('db_batch_no_nullable', batchCol?.COLUMN_TYPE === 'varchar(64)' && batchCol?.IS_NULLABLE === 'YES' && batchCol?.COLUMN_DEFAULT === null, JSON.stringify(batchCol || {}));
check('db_batch_index', db.index?.length === 1 && db.index[0].INDEX_NAME === 'idx_purchase_order_batch_no' && db.index[0].COLUMN_NAME === 'batch_no' && db.index[0].NON_UNIQUE === 1, JSON.stringify(db.index || []));
check('db_no_legacy_rows', db.purchase_order_rows?.total === 0, JSON.stringify(db.purchase_order_rows || {}));
check('db_library_batch_columns', db.library_batch_columns?.length === 10, String(db.library_batch_columns?.length));
check('db_library_batch_unique', db.library_batch_indexes?.filter((i) => i.NON_UNIQUE === 0).map((i) => i.INDEX_NAME).join(',') === 'PRIMARY,uq_library_batch_batch_no,uq_library_batch_receipt_id', JSON.stringify(db.library_batch_indexes || []));
check('db_library_batch_empty_after_smoke', db.library_batch_rows?.total === 0, JSON.stringify(db.library_batch_rows || {}));
check('db_four_migrations', db.migrations?.length === 4, String(db.migrations?.length));
check('db_d2_migrations_applied', db.migrations?.slice(1).every((m) => m.applied_steps_count === 1 && m.rolled_back_at === null), JSON.stringify(db.migrations?.slice(1) || []));
check('smoke_pass', smokeData.status === 'D2_BATCH_SMOKE_PASS' && smokeData.batchQty?.join(',') === '4,6' && smokeData.finalStatus === 'completed' && smokeData.orderReceivedQty === 10, JSON.stringify(smokeData));
check('negative_pass', negativeData.status === 'D2_NEGATIVE_PASS' && negativeData.checks?.length === 6 && negativeData.stockDelta === 2, JSON.stringify(negativeData));

check('git_branch_main', git(['rev-parse', '--abbrev-ref', 'HEAD']) === 'main', git(['rev-parse', '--abbrev-ref', 'HEAD']));
check('git_five_commits', git(['rev-list', '--count', 'HEAD']) === '5', git(['rev-list', '--count', 'HEAD']));
check('git_clean', git(['status', '--porcelain']) === '', git(['status', '--porcelain']));
check('git_head_d2', /d2/i.test(git(['log', '-1', '--format=%s'])), git(['log', '-1', '--format=%s']));
check('env_not_tracked', !tracked.some((x) => x.endsWith('/.env') || x === '.env'), tracked.filter((x) => x.includes('.env')).join(','));
check('migrations_tracked', ['20261127090000_add_purchase_order_type_batch_no', '20261127091500_alter_purchase_order_order_type_varchar', '20261127094500_add_library_batch'].every((id) => tracked.some((x) => x.includes(id))), 'migration files');

const failed = checks.filter((c) => !c.ok);
const status = failed.length ? 'D2_CHECK_FAILED' : 'D2_READY';
const payload = {
  status,
  record_id: 'BOOK-WHOLESALE-D2-20261127',
  scope: 'purchase_order_fields_library_batch_partial_receipt',
  checked_at: '2026-11-27T08:52:00+08:00',
  checks: checks.length,
  passed: checks.length - failed.length,
  failed,
  git: {
    commit: git(['rev-parse', 'HEAD']),
    branch: git(['rev-parse', '--abbrev-ref', 'HEAD']),
    commits: Number(git(['rev-list', '--count', 'HEAD'])),
    tag: 'baseline-20261127',
    tracked_files: tracked.length,
  },
  database: {
    business_tables: db.business_table_count,
    business_columns: db.business_column_count,
    foreign_keys: db.foreign_key_count,
    order_type: orderCol,
    batch_no: batchCol,
    batch_index: db.index?.[0] || null,
    purchase_order_rows: db.purchase_order_rows,
    library_batch_columns: db.library_batch_columns,
    library_batch_indexes: db.library_batch_indexes,
    library_batch_rows: db.library_batch_rows,
    migrations: db.migrations,
  },
  smoke: smokeData,
  negative: negativeData,
  known_not_done: [
    'InventoryPool / StockMovement 库存真相未实现',
    '批次级库存余额、批次分配和出库扣减未实现',
  ],
  evidence: {
    schema,
    add_migration: addMigration,
    varchar_migration: varcharMigration,
    library_batch_migration: batchMigration,
    rollback,
    db_verify: dbVerify,
    smoke,
    negative,
    implementation_doc: d2Doc,
  },
};
fs.writeFileSync(path.join(OPS, 'D2-ACCEPTANCE.json'), JSON.stringify(payload, null, 2) + '\n', 'utf8');
fs.writeFileSync(path.join(OPS, 'D2-ACCEPTANCE.md'), [
  '# book-wholesale D2 验收',
  '',
  `- 状态：${status}`,
  `- 通过：${payload.passed}/${payload.checks}`,
  `- Git：${payload.git.branch} ${payload.git.commit}`,
  `- 数据库：${payload.database.business_tables} 表 / ${payload.database.business_columns} 字段 / ${payload.database.foreign_keys} 外键`,
  `- order_type：${payload.database.order_type?.COLUMN_TYPE} default=${payload.database.order_type?.COLUMN_DEFAULT}`,
  `- batch_no：${payload.database.batch_no?.COLUMN_TYPE} nullable=${payload.database.batch_no?.IS_NULLABLE}`,
  `- 分批冒烟：${payload.smoke.batchQty?.join(' + ')} = ${payload.smoke.orderReceivedQty}，最终 ${payload.smoke.finalStatus}`,
  `- 负例隔离：${payload.negative.status}，${payload.negative.checks?.length} 项通过`,
  `- 未完成：${payload.known_not_done.join('；')}`,
  '',
].join('\n'), 'utf8');
console.log(JSON.stringify({ status, checks: payload.checks, passed: payload.passed, failed }, null, 2));
process.exit(failed.length ? 1 : 0);
