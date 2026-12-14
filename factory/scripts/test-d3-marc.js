const fs = require('fs');
const { PrismaService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/prisma/prisma.service');
const { BibliographyService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/bibliography/bibliography.service');

const prisma = new PrismaService();
const service = new BibliographyService(prisma);
const outPath = 'D:/guli/projects/guli-factory/docs/projects/LIBRETAIL/D3-MARC-SAMPLE.json';

(async () => {
  try {
    const imported = await service.importSamples();
    if (imported.total !== 20) throw new Error(`样例总数应为 20，实际 ${imported.total}`);
    if (imported.ready !== 18 || imported.incomplete !== 2) {
      throw new Error(`期望 18 READY / 2 INCOMPLETE，实际 ${imported.ready}/${imported.incomplete}`);
    }

    const missing = await service.validate({ title: '缺 ISBN 样例', author: '作者', publisher: '出版社' });
    if (missing.status !== 'MARC_INCOMPLETE' || !missing.missing.includes('isbn')) {
      throw new Error('缺 ISBN 未判 MARC_INCOMPLETE');
    }

    const exported = await service.exportReady();
    if (exported.count !== 18) throw new Error(`导出应为 18 条，实际 ${exported.count}`);
    const records = await service.findAll();
    const incompleteRecords = records.filter((r) => r.status === 'MARC_INCOMPLETE');
    if (records.length < 20 || incompleteRecords.length !== 2) {
      throw new Error(`记录数或 INCOMPLETE 数不对：${records.length}/${incompleteRecords.length}`);
    }
    if (exported.records.some((r) => r.parsedJson?.missing?.length)) {
      throw new Error('导出产物包含缺字段记录');
    }

    const payload = {
      status: 'D3_MARC_SAMPLE_PASS',
      source: 'SAMPLE',
      total: imported.total,
      ready: imported.ready,
      incomplete: imported.incomplete,
      created: imported.created,
      skipped: imported.skipped,
      exported: exported.count,
      missingStatus: missing.status,
      missingFields: missing.missing,
      note: 'SAMPLE 只验证解析、缺字段拒绝和导出规则，不代表真实书目源可用',
    };
    fs.writeFileSync(outPath, JSON.stringify(payload, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify(payload, null, 2));
  } finally {
    await prisma.$disconnect();
  }
})().catch((e) => {
  console.error('D3_TEST_FAILED', e.stack || e.message);
  process.exit(1);
});
