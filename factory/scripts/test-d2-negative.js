const fs = require('fs');
const { PrismaService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/prisma/prisma.service');
const { PurchaseReceiptsService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/purchase-receipts/purchase-receipts.service');

const prisma = new PrismaService();
const service = new PurchaseReceiptsService(prisma);
const outputPath = 'D:/guli/projects/guli-factory/docs/projects/LIBRETAIL/D2-NEGATIVE.json';

(async () => {
  const stamp = Date.now();
  const orderIds = [];
  let book = null;
  let originalStock = 0;

  const makeOrder = async ({ supplier, user, bookId, title, isbn, orderType, suffix, qty }) => {
    const po = await prisma.purchaseOrder.create({
      data: {
        orderNo: `D2-N-${suffix}-${stamp}`,
        supplierId: supplier.id,
        planId: null,
        orderType,
        batchNo: null,
        status: 'supplier_confirmed',
        totalAmount: '10.00',
        freightAmount: '0.00',
        createdBy: user.id,
        items: {
          create: [{
            bookId,
            titleSnapshot: title,
            isbnSnapshot: isbn,
            quantity: qty,
            unitPrice: '10.00',
            lineAmount: `${qty * 10}.00`,
          }],
        },
      },
      include: { items: true },
    });
    orderIds.push(po.id);
    return po;
  };

  const makeReceipt = async ({ po, user, bookId, title, isbn, suffix }) => prisma.purchaseReceipt.create({
    data: {
      receiptNo: `D2-NR-${suffix}-${stamp}`,
      purchaseOrderId: po.id,
      status: 'draft',
      createdBy: user.id,
      items: {
        create: [{
          orderItemId: po.items[0].id,
          bookId,
          titleSnapshot: title,
          isbnSnapshot: isbn,
          expectedQty: po.items[0].quantity,
          receivedQty: po.items[0].quantity,
        }],
      },
    },
  });

  try {
    const supplier = await prisma.supplier.findFirst({ where: { deletedAt: null } });
    const user = await prisma.sysUser.findFirst();
    book = await prisma.book.findFirst();
    if (!supplier || !user || !book) throw new Error('缺少 supplier / sysUser / book 测试夹具');
    originalStock = book.stockQty;

    // 1. 非法采购单类型：确认入库必须拒绝，不创建批次、不改库存和单据状态。
    const invalidOrder = await makeOrder({
      supplier, user, bookId: book.id, title: book.title, isbn: book.isbn,
      orderType: 'UNKNOWN', suffix: 'BAD', qty: 1,
    });
    const invalidReceipt = await makeReceipt({
      po: invalidOrder, user, bookId: book.id, title: book.title, isbn: book.isbn, suffix: 'BAD',
    });

    let rejected = false;
    let rejectedMessage = '';
    try {
      await service.confirm(invalidReceipt.id.toString(), user.id.toString());
    } catch (e) {
      rejected = true;
      rejectedMessage = e.message;
    }
    if (!rejected) throw new Error('非法 orderType 的入库确认未被拒绝');
    const invalidReceiptAfter = await prisma.purchaseReceipt.findUnique({ where: { id: invalidReceipt.id } });
    const invalidBatchCount = await prisma.libraryBatch.count({ where: { purchaseOrderId: invalidOrder.id } });
    const stockAfterInvalid = await prisma.book.findUnique({ where: { id: book.id } });
    if (invalidReceiptAfter.status !== 'draft') throw new Error('拒绝后入库单状态被改动');
    if (invalidBatchCount !== 0) throw new Error('拒绝后仍创建了 LibraryBatch');
    if (stockAfterInvalid.stockQty !== originalStock) throw new Error('拒绝后库存被改动');

    // 2. 同一 ISBN 的两张图书馆配单：批次必须按采购单绑定，不能按 ISBN 串单。
    const orderA = await makeOrder({
      supplier, user, bookId: book.id, title: book.title, isbn: book.isbn,
      orderType: 'LIBRARY', suffix: 'A', qty: 1,
    });
    const orderB = await makeOrder({
      supplier, user, bookId: book.id, title: book.title, isbn: book.isbn,
      orderType: 'LIBRARY', suffix: 'B', qty: 1,
    });
    const receiptA = await makeReceipt({
      po: orderA, user, bookId: book.id, title: book.title, isbn: book.isbn, suffix: 'A',
    });
    const receiptB = await makeReceipt({
      po: orderB, user, bookId: book.id, title: book.title, isbn: book.isbn, suffix: 'B',
    });

    await service.confirm(receiptA.id.toString(), user.id.toString());
    await service.confirm(receiptB.id.toString(), user.id.toString());

    const batchA = await prisma.libraryBatch.findFirst({ where: { purchaseOrderId: orderA.id } });
    const batchB = await prisma.libraryBatch.findFirst({ where: { purchaseOrderId: orderB.id } });
    if (!batchA || !batchB) throw new Error('同 ISBN 双单未各自生成批次');
    if (batchA.batchNo === batchB.batchNo) throw new Error('同 ISBN 双单批次号重复');
    if (batchA.receiptId !== receiptA.id || batchB.receiptId !== receiptB.id) {
      throw new Error('批次未绑定各自入库单');
    }
    if (batchA.purchaseOrderId !== orderA.id || batchB.purchaseOrderId !== orderB.id) {
      throw new Error('批次未绑定各自采购单');
    }
    const stockAfterTwo = await prisma.book.findUnique({ where: { id: book.id } });
    if (stockAfterTwo.stockQty !== originalStock + 2) {
      throw new Error(`双单库存应为 ${originalStock + 2}，实际 ${stockAfterTwo.stockQty}`);
    }

    const payload = {
      status: 'D2_NEGATIVE_PASS',
      checks: [
        'invalid_order_type_rejected',
        'rejected_receipt_stays_draft',
        'rejected_creates_no_batch',
        'rejected_does_not_change_stock',
        'same_isbn_orders_bind_own_batches',
        'same_isbn_orders_have_distinct_batch_no',
      ],
      invalidOrderTypeMessage: rejectedMessage,
      orderA: orderA.orderNo,
      orderB: orderB.orderNo,
      batchA: batchA.batchNo,
      batchB: batchB.batchNo,
      stockDelta: stockAfterTwo.stockQty - originalStock,
    };
    fs.writeFileSync(outputPath, JSON.stringify(payload, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify(payload, null, 2));
  } finally {
    try {
      for (const orderId of orderIds) {
        await prisma.libraryBatch.deleteMany({ where: { purchaseOrderId: orderId } });
        await prisma.purchaseReceipt.deleteMany({ where: { purchaseOrderId: orderId } });
        await prisma.purchaseOrder.delete({ where: { id: orderId } });
      }
      if (book) await prisma.book.update({ where: { id: book.id }, data: { stockQty: originalStock } });
    } catch (cleanupError) {
      console.error('CLEANUP_FAILED', cleanupError.message);
    }
    await prisma.$disconnect();
  }
})().catch((e) => {
  console.error('NEGATIVE_FAILED', e.stack || e.message);
  process.exit(1);
});
