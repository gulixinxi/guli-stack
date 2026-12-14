const fs = require('fs');
const { PrismaService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/prisma/prisma.service');
const { PurchaseReceiptsService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/purchase-receipts/purchase-receipts.service');
const { SalesOrdersService } = require('D:/guli/projects/book-wholesale/book-server/dist/src/sales-orders/sales-orders.service');

const prisma = new PrismaService();
const receipts = new PurchaseReceiptsService(prisma);
const sales = new SalesOrdersService(prisma);
const outPath = 'D:/guli/projects/guli-factory/docs/projects/LIBRETAIL/SALES-ALLOCATION-TEST.json';

(async () => {
  let book = null;
  let originalStock = 0;
  let purchase = null;
  const salesOrderIds = [];
  const stamp = Date.now();

  try {
    const supplier = await prisma.supplier.findFirst({ where: { deletedAt: null } });
    const user = await prisma.sysUser.findFirst();
    book = await prisma.book.findFirst({ where: { deletedAt: null } });
    if (!supplier || !user || !book) throw new Error('缺少 supplier / sysUser / book 测试夹具');
    originalStock = book.stockQty;

    // 1. 先造一个 LIB_BATCH 池：采购 10 件并确认入库
    purchase = await prisma.purchaseOrder.create({
      data: {
        orderNo: `SALE-IN-${stamp}`,
        supplierId: supplier.id,
        planId: null,
        orderType: 'LIBRARY',
        batchNo: `B-SALE-${stamp}`,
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

    const receipt = await prisma.purchaseReceipt.create({
      data: {
        receiptNo: `SALE-R-${stamp}`,
        purchaseOrderId: purchase.id,
        status: 'draft',
        createdBy: user.id,
        items: {
          create: [{
            orderItemId: purchase.items[0].id,
            bookId: book.id,
            titleSnapshot: book.title,
            isbnSnapshot: book.isbn,
            expectedQty: 10,
            receivedQty: 10,
          }],
        },
      },
    });
    await receipts.confirm(receipt.id.toString(), user.id.toString());

    const batch = await prisma.libraryBatch.findFirst({ where: { purchaseOrderId: purchase.id } });
    const org = await prisma.organization.findUnique({ where: { code: 'ORG-LIB-001' } });
    const poolKey = `${book.id}:${org.id}:LIB_BATCH:${batch.id}`;
    const poolBefore = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    if (!batch || !poolBefore || poolBefore.balanceQty !== 10) throw new Error('入库池未就绪');

    // 2. 创建销售订单 6 件，确认、分配、出库
    const created = await sales.create({
      customerRef: `CUST-${stamp}`,
      lines: [{
        bookId: book.id.toString(),
        titleSnapshot: book.title,
        isbnSnapshot: book.isbn,
        qty: 6,
        priceSnapshot: '10.00',
      }],
    }, user.id.toString());
    salesOrderIds.push(BigInt(created.id));
    await sales.confirm(created.id);
    const allocated = await sales.allocate(created.id);
    if (allocated.status !== 'allocated') throw new Error('分配后订单状态不对');

    const poolAfterAllocate = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    if (poolAfterAllocate.balanceQty !== 10 || poolAfterAllocate.allocatedQty !== 6) {
      throw new Error(`分配后余额/占用应为 10/6，实际 ${poolAfterAllocate.balanceQty}/${poolAfterAllocate.allocatedQty}`);
    }
    const allocations = await prisma.inventoryAllocation.findMany({ where: { poolId: poolBefore.id } });
    if (allocations.length !== 1 || allocations[0].qty !== 6 || allocations[0].status !== 'ALLOCATED') {
      throw new Error('分配记录不正确');
    }

    // 3. 释放：订单回到 confirmed，占用归还，可重新分配
    const releaseOrder = await sales.create({
      customerRef: `CUST-REL-${stamp}`,
      lines: [{
        bookId: book.id.toString(),
        titleSnapshot: book.title,
        isbnSnapshot: book.isbn,
        qty: 4,
        priceSnapshot: '10.00',
      }],
    }, user.id.toString());
    salesOrderIds.push(BigInt(releaseOrder.id));
    await sales.confirm(releaseOrder.id);
    await sales.allocate(releaseOrder.id);
    const poolAfterReserve = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    if (poolAfterReserve.balanceQty !== 10 || poolAfterReserve.allocatedQty !== 10) {
      throw new Error(`释放前占用应为 10，实际 ${poolAfterReserve.allocatedQty}`);
    }
    const released = await sales.release(releaseOrder.id);
    const poolAfterRelease = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    const releasedAllocation = await prisma.inventoryAllocation.findFirst({
      where: { orderLine: { orderId: BigInt(releaseOrder.id) }, status: 'RELEASED' },
    });
    const releaseOrderRow = await prisma.salesOrder.findUnique({ where: { id: BigInt(releaseOrder.id) } });
    const releaseLineRow = await prisma.salesOrderLine.findFirst({ where: { orderId: BigInt(releaseOrder.id) } });
    if (released.status !== 'confirmed' || released.releasedQty !== 4) throw new Error('释放结果不对');
    if (poolAfterRelease.allocatedQty !== 6) throw new Error(`释放后占用应为 6，实际 ${poolAfterRelease.allocatedQty}`);
    if (releaseOrderRow.status !== 'confirmed' || releaseLineRow.allocatedQty !== 0) throw new Error('释放后订单/行占用未归零');
    if (!releasedAllocation) throw new Error('释放记录未标 RELEASED');

    // 4. 再分配后取消：取消必须自动释放占用，且不写负向流水
    await sales.allocate(releaseOrder.id);
    const poolAfterReallocate = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    if (poolAfterReallocate.allocatedQty !== 10) throw new Error('重新分配后占用应为 10');
    const cancelled = await sales.cancel(releaseOrder.id, user.id.toString());
    const poolAfterCancel = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    const cancelOrderRow = await prisma.salesOrder.findUnique({ where: { id: BigInt(releaseOrder.id) } });
    const cancelLineRow = await prisma.salesOrderLine.findFirst({ where: { orderId: BigInt(releaseOrder.id) } });
    const cancelMovements = await prisma.stockMovement.count({
      where: { refType: 'SALES_ORDER', refId: releaseOrder.id },
    });
    if (cancelled.status !== 'cancelled' || cancelled.releasedQty !== 4) throw new Error('取消结果不对');
    if (poolAfterCancel.allocatedQty !== 6) throw new Error(`取消后占用应为 6，实际 ${poolAfterCancel.allocatedQty}`);
    if (cancelOrderRow.status !== 'cancelled' || cancelLineRow.allocatedQty !== 0) throw new Error('取消后订单/行状态不对');
    if (cancelMovements !== 0) throw new Error('取消不应写负向流水');

    // 5. 已出库订单在出库后再验不能取消

    const shipped = await sales.ship(created.id, user.id.toString());
    const poolAfterShip = await prisma.inventoryPool.findUnique({ where: { poolKey } });
    const bookAfterShip = await prisma.book.findUnique({ where: { id: book.id } });
    const allocationAfter = await prisma.inventoryAllocation.findFirst({ where: { poolId: poolBefore.id } });
    const movement = await prisma.stockMovement.findFirst({
      where: { refType: 'SALES_ORDER', refId: created.id },
    });
    if (shipped.status !== 'shipped') throw new Error('出库后订单状态不对');
    if (poolAfterShip.balanceQty !== 4 || poolAfterShip.allocatedQty !== 0) throw new Error('出库后池余额/占用不对');
    if (bookAfterShip.stockQty !== originalStock + 4) throw new Error('出库未双写 book.stock_qty');
    if (allocationAfter.status !== 'OUTBOUND' || movement.qtyDelta !== -6) throw new Error('出库记录不对');

    let shippedCancelRejected = false;
    try {
      await sales.cancel(created.id, user.id.toString());
    } catch (e) {
      shippedCancelRejected = /已出库/.test(e.message);
    }
    if (!shippedCancelRejected) throw new Error('已出库订单未被拒绝取消');

    // 3. 余额 4 时再下 5 件：分配必须整体失败，不留下半分配
    const oversell = await sales.create({
      customerRef: `CUST-OVER-${stamp}`,
      lines: [{
        bookId: book.id.toString(),
        titleSnapshot: book.title,
        isbnSnapshot: book.isbn,
        qty: 5,
        priceSnapshot: '10.00',
      }],
    }, user.id.toString());
    salesOrderIds.push(BigInt(oversell.id));
    await sales.confirm(oversell.id);
    let rejected = false;
    try {
      await sales.allocate(oversell.id);
    } catch (e) {
      rejected = /库存不足/.test(e.message);
    }
    const oversellOrder = await prisma.salesOrder.findUnique({ where: { id: BigInt(oversell.id) } });
    const oversellAllocations = await prisma.inventoryAllocation.findMany({
      where: { orderLine: { orderId: BigInt(oversell.id) } },
    });
    if (!rejected || oversellOrder.status !== 'confirmed' || oversellAllocations.length !== 0) {
      throw new Error('超卖未整体拒绝或留下半分配');
    }

    const payload = {
      status: 'SALES_ALLOCATION_TEST_PASS',
      salesOrderNo: created.id,
      allocatedQty: 6,
      poolBefore: 10,
      poolAfterAllocateBalance: poolAfterAllocate.balanceQty,
      poolAfterAllocateReserved: poolAfterAllocate.allocatedQty,
      poolAfterShipBalance: poolAfterShip.balanceQty,
      poolAfterShipReserved: poolAfterShip.allocatedQty,
      bookStockDelta: bookAfterShip.stockQty - originalStock,
      movementQty: movement.qtyDelta,
      releaseStatus: released.status,
      releaseQty: released.releasedQty,
      poolAfterReleaseReserved: poolAfterRelease.allocatedQty,
      cancelStatus: cancelled.status,
      cancelReleasedQty: cancelled.releasedQty,
      poolAfterCancelReserved: poolAfterCancel.allocatedQty,
      cancelMovements,
      shippedCancelRejected,
      oversellRejected: rejected,
      oversellLeftAllocations: oversellAllocations.length,
      note: '测试后清理销售单、分配、采购入库、批次、库存池和流水，并还原 book.stock_qty',
    };
    fs.writeFileSync(outPath, JSON.stringify(payload, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify(payload, null, 2));
  } finally {
    try {
      for (const orderId of salesOrderIds) {
        await prisma.stockMovement.deleteMany({ where: { refType: 'SALES_ORDER', refId: orderId.toString() } });
        const lines = await prisma.salesOrderLine.findMany({ where: { orderId }, select: { id: true } });
        await prisma.inventoryAllocation.deleteMany({ where: { orderLineId: { in: lines.map((l) => l.id) } } });
        await prisma.salesOrderLine.deleteMany({ where: { orderId } });
        await prisma.salesOrder.delete({ where: { id: orderId } });
      }
      if (purchase) {
        const batches = await prisma.libraryBatch.findMany({ where: { purchaseOrderId: purchase.id }, select: { id: true } });
        await prisma.stockMovement.deleteMany({ where: { pool: { batchId: { in: batches.map((b) => b.id) } } } });
        await prisma.inventoryPool.deleteMany({ where: { batchId: { in: batches.map((b) => b.id) } } });
        await prisma.libraryBatch.deleteMany({ where: { purchaseOrderId: purchase.id } });
        await prisma.purchaseReceipt.deleteMany({ where: { purchaseOrderId: purchase.id } });
        await prisma.purchaseOrder.delete({ where: { id: purchase.id } });
      }
      if (book) await prisma.book.update({ where: { id: book.id }, data: { stockQty: originalStock } });
    } catch (cleanupError) {
      console.error('CLEANUP_FAILED', cleanupError.message);
    }
    await prisma.$disconnect();
  }
})().catch((e) => {
  console.error('SALES_TEST_FAILED', e.stack || e.message);
  process.exit(1);
});
