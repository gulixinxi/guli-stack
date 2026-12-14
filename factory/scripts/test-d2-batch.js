const fs = require('fs');
const { PrismaService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/prisma/prisma.service');
const { PurchaseReceiptsService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/purchase-receipts/purchase-receipts.service');

const prisma = new PrismaService();
const service = new PurchaseReceiptsService(prisma);

(async () => {
  let po = null;
  let book = null;
  const stamp = Date.now();

  try {
    const supplier = await prisma.supplier.findFirst({ where: { deletedAt: null } });
    const user = await prisma.sysUser.findFirst();
    book = await prisma.book.findFirst();
    if (!supplier || !user || !book) {
      throw new Error('缺少 supplier / sysUser / book 测试夹具');
    }
    const originalStock = book.stockQty;

    po = await prisma.purchaseOrder.create({
      data: {
        orderNo: `D2-T-${stamp}`,
        supplierId: supplier.id,
        planId: null,
        orderType: 'LIBRARY',
        batchNo: null,
        status: 'supplier_confirmed',
        totalAmount: '100.00',
        freightAmount: '0.00',
        createdBy: user.id,
        items: {
          create: [{
            bookId: book.id,
            titleSnapshot: book.title,
            isbnSnapshot: book.isbn,
            quantity: 10,
            unitPrice: '10.00',
            lineAmount: '100.00',
          }],
        },
      },
      include: { items: true },
    });

    const makeReceipt = async (suffix, qty, expected) => prisma.purchaseReceipt.create({
      data: {
        receiptNo: `D2-R${suffix}-${stamp}`,
        purchaseOrderId: po.id,
        status: 'draft',
        createdBy: user.id,
        items: {
          create: [{
            orderItemId: po.items[0].id,
            bookId: book.id,
            titleSnapshot: book.title,
            isbnSnapshot: book.isbn,
            expectedQty: expected,
            receivedQty: qty,
          }],
        },
      },
    });

    const r1 = await makeReceipt('1', 4, 10);
    const confirm1 = await service.confirm(r1.id.toString(), user.id.toString());
    const batch1 = await prisma.libraryBatch.findFirst({
      where: { purchaseOrderId: po.id },
      orderBy: { receivedAt: 'asc' },
    });
    const orderAfter1 = await prisma.purchaseOrder.findUnique({ where: { id: po.id } });

    if (!batch1 || batch1.totalQty !== 4 || batch1.receiptId !== r1.id) {
      throw new Error('第一批 LibraryBatch 不正确');
    }
    if (confirm1.batchNo !== batch1.batchNo) throw new Error('第一批返回 batchNo 不一致');
    if (orderAfter1.status !== 'receiving') throw new Error(`第一次部分入库状态应为 receiving，实际 ${orderAfter1.status}`);
    if (!orderAfter1.batchNo || orderAfter1.batchNo !== batch1.batchNo) {
      throw new Error('采购单首批 batch_no 未回绑');
    }

    const r2 = await makeReceipt('2', 6, 6);
    const confirm2 = await service.confirm(r2.id.toString(), user.id.toString());
    const batches = await prisma.libraryBatch.findMany({
      where: { purchaseOrderId: po.id },
      orderBy: { receivedAt: 'asc' },
    });
    const orderAfter2 = await prisma.purchaseOrder.findUnique({ where: { id: po.id } });
    const orderItem = await prisma.purchaseOrderItem.findFirst({ where: { purchaseOrderId: po.id } });

    if (batches.length !== 2) throw new Error(`LibraryBatch 数量应为 2，实际 ${batches.length}`);
    if (orderAfter2.status !== 'completed') throw new Error(`全部入库状态应为 completed，实际 ${orderAfter2.status}`);
    if (orderItem.receivedQty !== 10) throw new Error(`订单行 receivedQty 应为 10，实际 ${orderItem.receivedQty}`);
    if (batches[1].batchNo !== `${batches[0].batchNo}-02`) {
      throw new Error(`第二批 batchNo 应为 ${batches[0].batchNo}-02，实际 ${batches[1].batchNo}`);
    }
    if (confirm2.batchNo !== batches[1].batchNo) throw new Error('第二批返回 batchNo 不一致');

    const payload = {
      status: 'D2_BATCH_SMOKE_PASS',
      orderNo: po.orderNo,
      batchNos: batches.map((b) => b.batchNo),
      batchQty: batches.map((b) => b.totalQty),
      finalStatus: orderAfter2.status,
      orderReceivedQty: orderItem.receivedQty,
      purchaseOrderBatchNo: orderAfter2.batchNo,
    };
    fs.writeFileSync(
      'D:/guli/projects/guli-factory/docs/projects/LIBRETAIL/D2-BATCH-SMOKE.json',
      JSON.stringify(payload, null, 2) + '\n',
      'utf8',
    );
    console.log(JSON.stringify(payload, null, 2));
  } finally {
    try {
      if (po) {
        await prisma.libraryBatch.deleteMany({ where: { purchaseOrderId: po.id } });
        await prisma.purchaseReceipt.deleteMany({ where: { purchaseOrderId: po.id } });
        await prisma.purchaseOrder.delete({ where: { id: po.id } });
      }
      if (book) {
        await prisma.book.update({ where: { id: book.id }, data: { stockQty: book.stockQty } });
      }
    } catch (cleanupError) {
      console.error('CLEANUP_FAILED', cleanupError.message);
    }
    await prisma.$disconnect();
  }
})().catch((e) => {
  console.error('SMOKE_FAILED', e.stack || e.message);
  process.exit(1);
});
