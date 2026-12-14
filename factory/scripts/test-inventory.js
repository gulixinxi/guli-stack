const fs = require('fs');
const { PrismaService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/prisma/prisma.service');
const { PurchaseReceiptsService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/purchase-receipts/purchase-receipts.service');
const { InventoryService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/inventory/inventory.service');

const prisma = new PrismaService();
const receipts = new PurchaseReceiptsService(prisma);
const inventory = new InventoryService(prisma);
const outPath = 'D:/guli/projects/guli-factory/docs/projects/LIBRETAIL/INVENTORY-TEST.json';

(async () => {
  let book = null;
  let originalStock = 0;
  let po = null;
  const stamp = Date.now();

  try {
    const supplier = await prisma.supplier.findFirst({ where: { deletedAt: null } });
    const user = await prisma.sysUser.findFirst();
    book = await prisma.book.findFirst({ where: { deletedAt: null } });
    if (!supplier || !user || !book) throw new Error('缺少 supplier / sysUser / book 测试夹具');
    originalStock = book.stockQty;

    po = await prisma.purchaseOrder.create({
      data: {
        orderNo: `INV-T-${stamp}`,
        supplierId: supplier.id,
        planId: null,
        orderType: 'LIBRARY',
        batchNo: `B-INV-${stamp}`,
        status: 'supplier_confirmed',
        totalAmount: '50.00',
        freightAmount: '0.00',
        createdBy: user.id,
        items: {
          create: [{
            bookId: book.id,
            titleSnapshot: book.title,
            isbnSnapshot: book.isbn,
            quantity: 5,
            unitPrice: '10.00',
            lineAmount: '50.00',
          }],
        },
      },
      include: { items: true },
    });

    const receipt = await prisma.purchaseReceipt.create({
      data: {
        receiptNo: `INV-R-${stamp}`,
        purchaseOrderId: po.id,
        status: 'draft',
        createdBy: user.id,
        items: {
          create: [{
            orderItemId: po.items[0].id,
            bookId: book.id,
            titleSnapshot: book.title,
            isbnSnapshot: book.isbn,
            expectedQty: 5,
            receivedQty: 5,
          }],
        },
      },
    });

    const confirm = await receipts.confirm(receipt.id.toString(), user.id.toString());
    const batch = await prisma.libraryBatch.findFirst({ where: { purchaseOrderId: po.id } });
    if (!batch) throw new Error('确认后未生成 LibraryBatch');

    const poolKey = `${book.id}:${(await prisma.organization.findUnique({ where: { code: 'ORG-LIB-001' } })).id}:LIB_BATCH:${batch.id}`;
    const poolAfterIn = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    const bookAfterIn = await prisma.book.findUnique({ where: { id: book.id } });
    const inMovement = await prisma.stockMovement.findFirst({
      where: { refType: 'PURCHASE_RECEIPT', refId: receipt.id.toString(), poolId: poolAfterIn.id },
    });
    if (!poolAfterIn || poolAfterIn.balanceQty !== 5) throw new Error('收货未入 LIB_BATCH 池');
    if (bookAfterIn.stockQty !== originalStock + 5) throw new Error('收货未双写 book.stock_qty');
    if (!inMovement || inMovement.qtyDelta !== 5) throw new Error('收货未写正向流水');

    const outKey = `OUT:TEST:${stamp}:${book.id}`;
    const out1 = await inventory.outbound({
      bookId: book.id.toString(),
      batchId: batch.id.toString(),
      quantity: 2,
      refType: 'INVENTORY_TEST',
      refId: `OUT-${stamp}`,
      idempotencyKey: outKey,
    }, user.id.toString());

    const poolAfterOut = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    const bookAfterOut = await prisma.book.findUnique({ where: { id: book.id } });
    const outMovement = await prisma.stockMovement.findUnique({ where: { idempotencyKey: outKey } });
    if (poolAfterOut.balanceQty !== 3) throw new Error(`出库后池余额应为 3，实际 ${poolAfterOut.balanceQty}`);
    if (bookAfterOut.stockQty !== originalStock + 3) throw new Error('出库未双写 book.stock_qty');
    if (outMovement.qtyDelta !== -2) throw new Error('出库未写负向流水');

    const idempotent = await inventory.outbound({
      bookId: book.id.toString(),
      batchId: batch.id.toString(),
      quantity: 2,
      refType: 'INVENTORY_TEST',
      refId: `OUT-${stamp}`,
      idempotencyKey: outKey,
    }, user.id.toString());
    const poolAfterIdem = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    if (!idempotent.idempotent || poolAfterIdem.balanceQty !== 3) throw new Error('重复出库未幂等');

    let rejected = false;
    try {
      await inventory.outbound({
        bookId: book.id.toString(),
        batchId: batch.id.toString(),
        quantity: 4,
        refType: 'INVENTORY_TEST',
        refId: `OUT-FAIL-${stamp}`,
        idempotencyKey: `OUT:FAIL:${stamp}:${book.id}`,
      }, user.id.toString());
    } catch (e) {
      rejected = /余额不足/.test(e.message);
    }
    const poolAfterReject = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    if (!rejected || poolAfterReject.balanceQty !== 3) throw new Error('余额不足未拒绝或余额被改动');

    const payload = {
      status: 'INVENTORY_TEST_PASS',
      orderNo: po.orderNo,
      batchNo: batch.batchNo,
      poolType: poolAfterIn.poolType,
      inboundQty: 5,
      outboundQty: 2,
      balanceQty: poolAfterReject.balanceQty,
      bookStockDelta: bookAfterOut.stockQty - originalStock,
      idempotentSecondCall: idempotent.idempotent,
      insufficientRejected: rejected,
      movementInbound: inMovement.qtyDelta,
      movementOutbound: outMovement.qtyDelta,
      note: '测试后清理 batch / receipt / order / 测试池和流水，并还原 book.stock_qty',
    };
    fs.writeFileSync(outPath, JSON.stringify(payload, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify(payload, null, 2));
  } finally {
    try {
      if (po) {
        const batches = await prisma.libraryBatch.findMany({ where: { purchaseOrderId: po.id }, select: { id: true } });
        const batchIds = batches.map((b) => b.id);
        await prisma.stockMovement.deleteMany({
          where: {
            OR: [
              { refType: 'PURCHASE_RECEIPT', refId: { contains: '' } },
              { refType: 'INVENTORY_TEST' },
            ],
            pool: { batchId: { in: batchIds } },
          },
        });
        await prisma.inventoryPool.deleteMany({ where: { batchId: { in: batchIds } } });
        await prisma.libraryBatch.deleteMany({ where: { purchaseOrderId: po.id } });
        await prisma.purchaseReceipt.deleteMany({ where: { purchaseOrderId: po.id } });
        await prisma.purchaseOrder.delete({ where: { id: po.id } });
      }
      if (book) await prisma.book.update({ where: { id: book.id }, data: { stockQty: originalStock } });
    } catch (cleanupError) {
      console.error('CLEANUP_FAILED', cleanupError.message);
    }
    await prisma.$disconnect();
  }
})().catch((e) => {
  console.error('INVENTORY_TEST_FAILED', e.stack || e.message);
  process.exit(1);
});
