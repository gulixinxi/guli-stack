const fs = require('fs');
const { PrismaService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/prisma/prisma.service');

const prisma = new PrismaService();
const outDir = 'D:/guli/projects/guli-factory/docs/projects/LIBRETAIL';

(async () => {
  try {
    const libOrg = await prisma.organization.findUnique({ where: { code: 'ORG-LIB-001' } });
    if (!libOrg) throw new Error('缺少 ORG-LIB-001，先跑迁移');

    const books = await prisma.book.findMany({
      where: { deletedAt: null, stockQty: { gt: 0 } },
      select: { id: true, stockQty: true, title: true },
      orderBy: { id: 'asc' },
    });

    const before = {
      status: 'INVENTORY_BACKFILL_BEFORE',
      books: books.map((b) => ({ id: b.id.toString(), title: b.title, stockQty: b.stockQty })),
      total: books.reduce((sum, b) => sum + b.stockQty, 0),
      capturedAt: new Date().toISOString(),
    };
    fs.writeFileSync(`${outDir}/INVENTORY-BACKFILL-BEFORE.json`, JSON.stringify(before, null, 2) + '\n', 'utf8');

    let createdPools = 0;
    let createdMovements = 0;
    let skipped = 0;

    for (const book of books) {
      const poolKey = `${book.id}:${libOrg.id}:LEGACY:NONE`;
      const idempotencyKey = `BACKFILL:${book.id}:LEGACY`;

      await prisma.$transaction(async (tx) => {
        let pool = await tx.inventoryPool.findUnique({ where: { poolKey } });
        if (!pool) {
          pool = await tx.inventoryPool.create({
            data: {
              poolKey,
              bookId: book.id,
              orgId: libOrg.id,
              poolType: 'LEGACY',
              batchId: null,
              balanceQty: book.stockQty,
            },
          });
          createdPools += 1;
        }

        const existingMovement = await tx.stockMovement.findUnique({ where: { idempotencyKey } });
        if (existingMovement) {
          skipped += 1;
          return;
        }

        await tx.stockMovement.create({
          data: {
            poolId: pool.id,
            qtyDelta: book.stockQty,
            refType: 'BACKFILL',
            refId: 'LEGACY',
            idempotencyKey,
            actorId: null,
          },
        });
        createdMovements += 1;
      });
    }

    const [bookSum, poolSum] = await Promise.all([
      prisma.book.aggregate({ where: { deletedAt: null }, _sum: { stockQty: true } }),
      prisma.inventoryPool.aggregate({ _sum: { balanceQty: true } }),
    ]);
    const bookTotal = bookSum._sum.stockQty ?? 0;
    const poolTotal = poolSum._sum.balanceQty ?? 0;

    const result = {
      status: bookTotal === poolTotal ? 'INVENTORY_BACKFILL_PASS' : 'INVENTORY_BACKFILL_MISMATCH',
      orgCode: libOrg.code,
      bookCount: books.length,
      createdPools,
      createdMovements,
      skipped,
      bookStockTotal: bookTotal,
      poolBalanceTotal: poolTotal,
      difference: poolTotal - bookTotal,
      checkedAt: new Date().toISOString(),
    };
    fs.writeFileSync(`${outDir}/INVENTORY-BACKFILL.json`, JSON.stringify(result, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify(result, null, 2));
    if (result.status !== 'INVENTORY_BACKFILL_PASS') process.exitCode = 1;
  } finally {
    await prisma.$disconnect();
  }
})().catch((e) => {
  console.error('BACKFILL_FAILED', e.stack || e.message);
  process.exit(1);
});
