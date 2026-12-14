# 图书馆配 MVP — BASELINE-01（现状基线）

- 文档 ID：`BASELINE-LIBRETAIL-01`
- 版本：`v0.1`
- 状态：`DRAFT`（静态事实已成，活库部分 NOT_RUN）
- projectId：`LIBRETAIL`
- 任务：`LIB-G0-02`
- 采样时刻：2026-11-27 06:13–06:15（Asia/Taipei）
- 执行：谷粒·产品（只读；未改 `book-wholesale` 任何文件、未连库、未迁移、未写库）
- 被测对象：`D:\guli\projects\book-wholesale`（内部真实项目，非客户现场数据）
- 写集：仅 `docs/projects/LIBRETAIL/BASELINE-01.md` 与 `evidence/LIB-G0-02/A01/baseline-evidence.md`

---

## 0. 结论摘要

1. **静态事实已取全**：现库 24 个 model、9 个 enum，**没有** `Organization` / `InventoryPool` / `StockMovement` / `LibraryBatch` / `SalesOrder` / `PriceRule` / `MarcRecord` / `Settlement*` 任一对象；库存真相只有 `Book.stockQty` 一个整数。
2. **D2 的事实部分现在可以定了**：现有 `purchase_order`、`purchase_order_item`、`purchase_receipt_item` **均无 `order_type`、均无 `batch_no` 字段**。D2 的「方向」仍待 Owner，但「事实」已不再是待定。
3. **活库数据全部 NOT_RUN**：`192.168.2.228:63307` 从本机 TCP 超时、ping 100% 丢包，**表行数、库存汇总、采购/到货样本一律未取到**。本文任何数字都来自静态文件，不是库内统计。
4. **种子数据不覆盖采购/到货**：`seed.ts` 只造角色、用户、分类、图书、供应商、供应商账号，**采购单与到货单种子行为 0**，所以「采购/到货样本」在库可连之前拿不到真实样本，只能给形状。
5. **本基线不足以支撑「库存不串」判定**：现状无池、无流水、无批次，任何「同一 ISBN 分池」的断言在 v1 之前都没有对应字段可断言。

---

## 1. 静态事实 A — `schema.prisma`

来源：`D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma`
采样时刻：2026-11-27 06:13（Asia/Taipei）

| 项 | 值 |
|---|---|
| bytes | 31120 |
| 行数 | 647 |
| sha256 | `E766E573D73E3DBB66C184639974E4666ADFD0B542D8B48D8319435C1A0FE2C5` |
| datasource | `mysql`，`url = env("DATABASE_URL")` |
| model 数 | 24 |
| enum 数 | 9 |
| `prisma/migrations` | **不存在**（Test-Path = False） |

### 1.1 model 全清单（24）

`SysUser`、`SysRole`、`SysPermission`、`SysUserRole`、`SysRolePermission`、`SysOperationLog`、`BookCategory`、`Book`、`Supplier`、`SupplierUser`、`PurchasePlan`、`PurchasePlanItem`、`PurchasePlanSupplier`、`Quotation`、`QuotationItem`、`PriceCompareResult`、`PurchaseOrder`、`SupplierQuotation`、`SupplierCatalog`、`SupplierApiConfig`、`PurchaseOrderItem`、`SysNotification`、`PurchaseReceipt`、`PurchaseReceiptItem`

### 1.2 enum 全清单（9）

`UserStatus`、`SupplierStatus`、`PlanStatus`、`PlanSupplierStatus`、`PlanType`、`QuotationStatus`、`PurchaseOrderStatus`、`ReceiptStatus`、`CompareType`

### 1.3 每个 model 的字段数 / 关系数

| model | 表名 | 标量字段 | 正向关系 | 反向关系 | unique | index |
|---|---|---|---|---|---|---|
| SysUser | sys_user | 13 | 0 | 7 | 0 | 1 |
| SysRole | sys_role | 8 | 0 | 2 | 0 | 0 |
| SysPermission | sys_permission | 10 | 0 | 1 | 0 | 1 |
| SysUserRole | sys_user_role | 4 | 2 | 0 | 1 | 2 |
| SysRolePermission | sys_role_permission | 4 | 2 | 0 | 1 | 2 |
| SysOperationLog | sys_operation_log | 11 | 1 | 0 | 0 | 2 |
| BookCategory | book_category | 11 | 0 | 1 | 0 | 1 |
| Book | book | 19 | 1 | 5 | 0 | 3 |
| Supplier | supplier | 16 | 1 | 7 | 0 | 2 |
| SupplierUser | supplier_user | 12 | 1 | 0 | 0 | 1 |
| PurchasePlan | purchase_plan | 13 | 1 | 5 | 0 | 3 |
| PurchasePlanItem | purchase_plan_item | 15 | 4 | 2 | 0 | 3 |
| PurchasePlanSupplier | purchase_plan_supplier | 8 | 2 | 0 | 1 | 2 |
| Quotation | quotation | 14 | 2 | 2 | 0 | 3 |
| QuotationItem | quotation_item | 13 | 3 | 1 | 0 | 3 |
| PriceCompareResult | price_compare_result | 16 | 6 | 0 | 0 | 4 |
| PurchaseOrder | purchase_order | 18 | 3 | 2 | 0 | 4 |
| SupplierQuotation | supplier_quotation | 9 | 1 | 1 | 0 | 1 |
| SupplierCatalog | supplier_catalog | 24 | 3 | 1 | 1 | 4 |
| SupplierApiConfig | supplier_api_config | 12 | 1 | 0 | 0 | 0 |
| PurchaseOrderItem | purchase_order_item | 14 | 3 | 1 | 0 | 3 |
| SysNotification | sys_notification | 10 | 1 | 0 | 0 | 2 |
| PurchaseReceipt | purchase_receipt | 10 | 2 | 1 | 0 | 3 |
| PurchaseReceiptItem | purchase_receipt_item | 10 | 3 | 0 | 0 | 3 |

> 口径：标量字段 = 非 model 类型的列；正向关系 = 单值外键字段；反向关系 = 数组型关系字段。三个数都由 `schema.prisma` 逐行解析得出，脚本见 §7。

### 1.4 馆配相关 model 的完整字段（脱敏无关，均为结构字段）

**Book**（表 `book`，19 标量 + 1 正向 + 5 反向）
标量：`id:BigInt`、`internalCode:String`、`isbn:String`、`title:String`、`subtitle:String`、`author:String`、`publisher:String`、`edition:String`、`publishDate:DateTime`、`price:Decimal`、`categoryId:BigInt`、`unit:String`、`coverUrl:String`、`stockQty:Int`、`status:UserStatus`、`remark:String`、`createdAt`、`updatedAt`、`deletedAt`
正向：`category->BookCategory`；反向：`planItems[]`、`quotationItems[]`、`purchaseOrderItems[]`、`catalogs[]`、`receiptItems[]`
索引：`isbn`、`categoryId`、`title`。**`isbn` 无唯一约束。**

**PurchaseOrder**（表 `purchase_order`，18 标量 + 3 正向 + 2 反向）
标量：`id`、`orderNo:String`、`supplierId:BigInt`、`planId:BigInt`、`status:PurchaseOrderStatus`、`totalAmount:Decimal`、`freightAmount:Decimal`、`deliveryDate:DateTime`、`contactPerson:String`、`contactPhone:String`、`address:String`、`remark:String`、`createdBy:BigInt`、`confirmedAt`、`supplierConfirmedAt`、`createdAt`、`updatedAt`、`deletedAt`
正向：`supplier->Supplier`、`plan->PurchasePlan`、`creator->SysUser`；反向：`items[]`、`receipts[]`

**PurchaseOrderItem**（表 `purchase_order_item`，14 标量 + 3 正向 + 1 反向）
标量：`id`、`purchaseOrderId`、`planItemId`、`bookId`、`internalCodeSnapshot`、`isbnSnapshot`、`titleSnapshot`、`supplierCode`、`quantity:Int`、`unitPrice:Decimal`、`lineAmount:Decimal`、`receivedQty:Int`、`remark`、`createdAt`
正向：`purchaseOrder`、`planItem`、`book`；反向：`receiptItems[]`

**PurchaseReceipt**（表 `purchase_receipt`，10 标量 + 2 正向 + 1 反向）
标量：`id`、`receiptNo:String`、`purchaseOrderId:BigInt`、`status:ReceiptStatus`、`receivedAt`、`remark`、`createdBy`、`createdAt`、`updatedAt`、`deletedAt`
正向：`purchaseOrder`、`creator`；反向：`items[]`

**PurchaseReceiptItem**（表 `purchase_receipt_item`，10 标量 + 3 正向）
标量：`id`、`receiptId`、`orderItemId`、`bookId`、`isbnSnapshot`、`titleSnapshot`、`expectedQty:Int`、`receivedQty:Int`、`remark`、`createdAt`
正向：`receipt`、`orderItem`、`book`

**PurchasePlan**（表 `purchase_plan`，13 标量 + 1 正向 + 5 反向）
标量：`id`、`planNo`、`title`、`planType:PlanType`、`status:PlanStatus`、`quoteDeadline`、`expectedDeliveryDate`、`createdBy`、`publishedAt`、`remark`、`createdAt`、`updatedAt`、`deletedAt`
正向：`creator->SysUser`；反向：`items[]`、`planSuppliers[]`、`quotations[]`、`compareResults[]`、`purchaseOrders[]`

**PurchasePlanItem**（表 `purchase_plan_item`，15 标量 + 4 正向 + 2 反向）
标量：`id`、`planId`、`bookId`、`supplierCatalogId`、`internalCodeSnapshot`、`isbnSnapshot`、`titleSnapshot`、`authorSnapshot`、`publisherSnapshot`、`priceSnapshot:Decimal`、`supplierCode`、`supplyPriceSnapshot:Decimal`、`quantity:Int`、`remark`、`createdAt`
正向：`plan`、`book`、`supplierCatalog`、`compareResult`；反向：`quotationItems[]`、`purchaseOrderItems[]`

**SupplierCatalog**（表 `supplier_catalog`，24 标量 + 3 正向 + 1 反向）
标量：`id`、`supplierId`、`quotationId`、`supplierCode`、`isbn`、`title`、`author`、`publisher`、`edition`、`supplyPrice:Decimal`、`stockQty:Int?`、`deliveryDays:Int?`、`discount:Decimal?`、`publishYear`、`category`、`printSheets:Decimal?`、`printColor`、`bookSize`、`applicableScope`、`volumesPerSet:Int?`、`source`、`bookId`、`createdAt`、`updatedAt`
正向：`supplier`、`quotation`、`book`；反向：`planItems[]`
唯一键：`@@unique([supplierId, isbn])` —— **同一 ISBN 在不同供应商目录里各有一行，这是现状「一份主数据」最大的反例点。**

**Supplier**（表 `supplier`，16 标量 + 1 正向 + 7 反向）
标量：`id`、`code`、`name`、`shortName`、`contactPerson`、`contactPhone`、`address`、`bankName`、`bankAccount`、`taxNo`、`creditLevel`、`cooperationStatus:SupplierStatus`、`remark`、`createdAt`、`updatedAt`、`deletedAt`
正向：`apiConfig->SupplierApiConfig`；反向：`supplierUsers[]`、`planSuppliers[]`、`quotations[]`、`compareResults[]`、`purchaseOrders[]`、`catalogs[]`、`supplierQuotations[]`

### 1.5 现状与馆配目标的差距（结构层事实，非推断）

| 目标对象 | 现状是否存在 | 现状最接近的东西 |
|---|---|---|
| `Organization`（组织/渠道边界） | **不存在** | 全库无 `org_id`、无渠道字段，只有 `supplierId` |
| `InventoryPool`（池） | **不存在** | 无池概念 |
| `StockMovement`（流水） | **不存在** | 无流水表 |
| `LibraryBatch` / `InventoryBatch`（批次） | **不存在** | 无批次号字段，见 §1.6 |
| `SalesOrder`（销售订单） | **不存在** | 只有 `PurchaseOrder`（向供应商采购） |
| `PriceRule`（价格规则） | **不存在** | 价格是 `Book.price` / `unitPrice` / `lineAmount` 快照散落 |
| `MarcRecord` | **不存在** | `Book` 无任何 MARC 字段 |
| `Settlement*`（结算） | **不存在** | 无结算表 |
| 库存真相 | 退化 | `Book.stockQty:Int` 单整数，无批次、无组织、无流水 |

### 1.6 D2 的静态结论（事实层）

| 表 | 有 `order_type`？ | 有 `batch_no` / `batchNo`？ | 结论 |
|---|---|---|---|
| `purchase_order` | 否 | 否 | 现有采购单**无法**承载「订单类型 + 批次号」 |
| `purchase_order_item` | 否 | 否 | 行级也无处挂批次 |
| `purchase_receipt` | 否 | 否 | 到货单无处挂批次 |
| `purchase_receipt_item` | 否 | 否 | 到货行只有 `expectedQty` / `receivedQty` |
| `purchase_plan_item` | 否 | 否（但有 `isbnSnapshot`、`titleSnapshot`） | 计划行可作关联锚点 |

→ D2 的事实结论：**现有采购/到货链路 4 张表全部没有订单类型与批次号**。这既是「必须补字段」的成本说明，也说明 `PurchasePlanItem → PurchaseOrderItem → PurchaseReceiptItem` 这条现有外键链是目前唯一可用的关联路径。D2 的方向（补字段 vs 另建关联）仍由 Owner 拍。

### 1.7 `book-server/src` 模块清单（现状）

`auth`、`books`、`categories`、`common`、`comparisons`、`notifications`、`prisma`、`purchase-orders`、`purchase-plans`、`purchase-receipts`、`quotations`、`roles`、`scheduler`、`supplier-api-configs`、`supplier-catalogs`、`supplier-users`、`suppliers`、`users`（18 个）

**无** `library` / `marc` / `inventory` / `retail` / `pricing` / `settlement` 模块。
其他：`prisma/migrations` 不存在；`node_modules` 不存在；`book-server/scripts` 仅 `clear-plan-data.ts`。

---

## 2. 静态事实 B — `seed.ts`（样本形状）

来源：`D:\guli\projects\book-wholesale\book-server\prisma\seed.ts`
采样时刻：2026-11-27 06:14（Asia/Taipei）

| 项 | 值 |
|---|---|
| bytes | 9096 |
| 行数 | 266 |
| sha256 | `F34B41D3612CEA406ED10A5A3817B14063760E24A5E835839B969EC20CBA9642` |
| 写入方式 | 全部 `upsert`，按业务键幂等 |

### 2.1 种子会创建的对象（计数来自 seed.ts 源码）

| 对象 | 种子条数 | 业务键 | 字段形状（脱敏） |
|---|---|---|---|
| `sys_role` | 3 | `code` | `SUPER_ADMIN` / `PURCHASE_MANAGER` / `PURCHASE_STAFF`，含 `name`、`remark` |
| `sys_user` | 2 | `username` | `admin`（`isAdmin=true`）、`purchaser01`（`isAdmin=false`），含 `nickname`/`realName`/`passwordHash` |
| `sys_user_role` | 2 | `userId+roleId` | admin→角色1、staff→角色2 |
| `book_category` | 4 | `code` | 2 个一级（`level=1`）+ 2 个二级（`parentId` 指向一级），带 `name`、`sortNo` |
| `book` | 4 | `internalCode` | `BK-CS-001`/`BK-CS-002`/`BK-CS-003`/`BK-MG-001`；含 `isbn`、`title`、`author`、`publisher`、`edition`、`price:Decimal`、`categoryId`、`unit`、`status` |
| `supplier` | 2 | `code` | `SUP-001`/`SUP-002`；含 `name`、`shortName`、`contactPerson`、`contactPhone`、`address`、`cooperationStatus`、`creditLevel` |
| `supplier_user` | 2 | `username` | `sup001_user`/`sup002_user`；含 `supplierId`、`realName`、`mobile`、`passwordHash` |
| `purchase_order` | **0** | — | seed 不建采购单 |
| `purchase_order_item` | **0** | — | seed 不建采购行 |
| `purchase_receipt` | **0** | — | seed 不建到货单 |
| `purchase_receipt_item` | **0** | — | seed 不建到货行 |

### 2.2 脱敏说明

本文只写结构与占位，不写真值：

- 人员真名（`realName`、`contactPerson`）→ `<人员名>`
- 手机/座机（`mobile`、`contactPhone`）→ `<手机号>` / `<电话>`
- 地址（`address`）→ `<地址>`
- 金额（`price`、`unitPrice`、`totalAmount`、`lineAmount`、银行账号 `bankAccount`）→ `<金额>` / `<银行账号>`，只保留 `Decimal(10,2)` / `Decimal(12,2)` 的类型与精度
- 供应商名称 → `<供应商A>` / `<供应商B>`

### 2.3 从样本形状得到的三条产品事实

1. **`Book` 是书目主数据，但 ISBN 不唯一**：`book.isbn` 只有索引、没有唯一约束；唯一约束只落在 `supplier_catalog(supplierId, isbn)`。同一 ISBN 在多个供应商目录里会重复出现，**「一份图书主数据」在现状下不成立**——这是 G1 要先解决的第一个硬事实。
2. **图书与供应商目录是双价格体系**：`Book.price`（零售/门市价口径）与 `SupplierCatalog.supplyPrice`（供货价口径）并存，`PurchasePlanItem.supplyPriceSnapshot` 又存第三份快照。馆配结算要用哪一口径，现状没有答案。
3. **到货只有数量，没有身份**：`PurchaseReceiptItem` 记 `expectedQty`/`receivedQty`，**不记批号、不记供应商实物批次**。同一次到货的 N 册在现状里无法区分批次，馆配「批次」必须新建。

---

## 3. 活库事实 — 表行数 / 库存汇总 / 采购到货样本：**全部 NOT_RUN**

采样时刻：2026-11-27 06:14（Asia/Taipei）

### 3.1 连接目标（取自 `book-server/.env`，口令未记录、未落盘）

| 项 | 值 |
|---|---|
| 协议 | `mysql` |
| 主机 | `192.168.2.228` |
| 端口 | `63307` |
| 库名 | `book_supply` |
| 用户 | `root` |
| 口令 | 已配置（长度 9），**本文不记录、不复制** |

### 3.2 连通性尝试与失败原文

**尝试 1 — TCP 探测**
```
Test-NetConnection -ComputerName 192.168.2.228 -Port 63307
```
输出：
```
ComputerName     : 192.168.2.228
RemoteAddress    : 192.168.2.228
RemotePort       : 63307
TcpTestSucceeded : False
PingSucceeded    : False
```

**尝试 2 — ping**
```
ping -n 2 192.168.2.228
```
输出：
```
Pinging 192.168.2.228 with 32 bytes of data:
PING: transmit failed. 发送失败。
PING: transmit failed. 发送失败。

Ping statistics for 192.168.2.228:
    Packets: Sent = 2, Received = 0, Lost = 2 (100% loss),
```

**尝试 3 — Node TCP 连接（拿错误码）**
```js
// $env:TEMP\lib_g0_tcp.js
const net = require('net');
const s = net.connect({host:'192.168.2.228', port:63307, timeout:8000});
s.on('connect',  () => { console.log('CONNECTED (unexpected)'); s.destroy(); });
s.on('timeout', () => { console.log('ETIMEDOUT after 8000ms'); s.destroy(); });
s.on('error',    (e) => { console.log('ERROR code='+e.code+' syscall='+e.syscall+' msg='+e.message); });
```
输出：
```
2026-11-26T22:14:24.506Z ETIMEDOUT after 8000ms to 192.168.2.228:63307
```

### 3.3 判定

- **表行数：NOT_RUN**（未连通）
- **库存汇总（`SUM(book.stock_qty)` 等）：NOT_RUN**（未连通）
- **采购/到货真实样本：NOT_RUN**（未连通；且 `seed.ts` 不含采购/到货种子，样本只能来自库内既有数据）
- 失败性质：**网络层不可达（ETIMEDOUT / 100% 丢包）**，不是认证失败、不是库不存在。三种可能：机器未开机 / 库迁到别处 / 网段不通。**待 Owner 给可达地址**（大鱼 B4）。

### 3.4 附带阻断（本机侧，即使地址通了也要先解）

- `book-server/node_modules` **不存在** → `npx prisma` 与任何 Node 侧取数都要先 `npm install`。
- 本机 **无 mysql 客户端**（`Get-Command mysql` 无输出）→ 用 MySQL CLI 或临时装客户端两条路可选。
- `prisma/migrations` 不存在 → 无法用 `migrate status` 反推库结构，只能直连查 `information_schema`。

---

## 4. 可重跑命令清单（地址可达后按序执行）

全部只读；只写 `docs/projects/LIBRETAIL/` 下的证据文件，不写库。

```powershell
# 0) 依赖（本机 node_modules 缺失）
cd D:\guli\projects\book-wholesale\book-server
npm install                       # 只装依赖，不改 schema，不触发 migrate

# 1) 连通性（先测，别急着查）
Test-NetConnection -ComputerName <HOST> -Port <PORT>
ping -n 2 <HOST>
node $env:TEMP\lib_g0_tcp.js     # 换 HOST/PORT

# 2) 表行数（MySQL CLI）
mysql -h <HOST> -P <PORT> -u <USER> -p <DB> -e "SELECT TABLE_NAME, TABLE_ROWS FROM information_schema.TABLES WHERE TABLE_SCHEMA='<DB>' ORDER BY TABLE_NAME;"

# 3) 库存汇总
mysql -h <HOST> -P <PORT> -u <USER> -p <DB> -e "SELECT COUNT(*) AS book_rows, SUM(stock_qty) AS stock_sum, SUM(stock_qty>0) AS books_with_stock, SUM(stock_qty<0) AS books_negative FROM book;"

# 4) 采购单样本（刻意不取金额字段，避免合同价外泄）
mysql -h <HOST> -P <PORT> -u <USER> -p <DB> -e "SELECT id,order_no,supplier_id,plan_id,status,created_by,created_at FROM purchase_order ORDER BY id DESC LIMIT 3;"

# 5) 采购行样本
mysql -h <HOST> -P <PORT> -u <USER> -p <DB> -e "SELECT id,purchase_order_id,plan_item_id,book_id,internal_code_snapshot,isbn_snapshot,title_snapshot,quantity,received_qty FROM purchase_order_item ORDER BY id DESC LIMIT 3;"

# 6) 到货单 + 到货行样本
mysql -h <HOST> -P <PORT> -u <USER> -p <DB> -e "SELECT id,receipt_no,purchase_order_id,status,created_by,created_at FROM purchase_receipt ORDER BY id DESC LIMIT 3;"
mysql -h <HOST> -P <PORT> -u <USER> -p <DB> -e "SELECT id,receipt_id,order_item_id,book_id,isbn_snapshot,title_snapshot,expected_qty,received_qty FROM purchase_receipt_item ORDER BY id DESC LIMIT 3;"

# 7) 同一 ISBN 跨供应商重复情况（验证 §2.3 第 1 条）
mysql -h <HOST> -P <PORT> -u <USER> -p <DB> -e "SELECT isbn, COUNT(*) c, COUNT(DISTINCT supplier_id) s FROM supplier_catalog GROUP BY isbn HAVING c>1 ORDER BY c DESC LIMIT 10;"

# 8) 结构与本基线一致性（不改库，仅导出）
cd D:\guli\projects\book-wholesale\book-server
npx prisma validate
npx prisma migrate diff --from-empty --to-schema-datamodel prisma/schema.prisma --script > <OUT>.sql
```

取到的活库数字必须逐条附：查询命令原文、输出原文、采样时刻、脱敏说明；金额类字段一律不入文档。

---

## 5. 对决策单 D1–D4 的事实影响

| 项 | 本基线能给的事实 | 仍待 Owner 的方向 |
|---|---|---|
| D1 两池能否互调 | 现状**根本没有池**，调拨无对象可调；现状唯一库存是 `Book.stockQty` 一个整数 | 调拨是否开、账随物走还是账随池 |
| D2 采购单字段 | **已定**：`purchase_order` / `purchase_order_item` / `purchase_receipt` / `purchase_receipt_item` 四表**均无 `order_type`、均无 `batch_no`** | 补字段到现有表，还是另立关联结构 |
| D3 ISBN/MARC 书目源 | 现状 `Book` 无 MARC 字段；`book.isbn` **无唯一约束**，`supplier_catalog` 有 `(supplierId, isbn)` 唯一键 → 现状 ISBN 可重复 | 谁提供书目源、更新频率；是否先在馆配侧收敛 ISBN 唯一性 |
| D4 馆配/零售是否同一开票主体 | 现状**只有供应商侧 `taxNo`/`bankAccount`**，**没有客户侧组织与开票主体字段**，也无零售订单 | 同一主体 / 拆主体（影响分账与发票） |

---

## 6. 未核与待定

| 编号 | 事项 | 状态 |
|---|---|---|
| U1 | 表行数（24 张表） | NOT_RUN，等可达地址 |
| U2 | `SUM(book.stock_qty)` 与负库存数 | NOT_RUN，等可达地址 |
| U3 | 采购单/到货单真实样本 | NOT_RUN，等可达地址 |
| U4 | 同一 ISBN 跨供应商重复条数 | NOT_RUN，等可达地址 |
| U5 | 活库实际表结构是否与 `schema.prisma` 一致（无 migrations，可能有漂移） | NOT_RUN |
| U6 | `192.168.2.228` 是关机、迁库还是网段不通 | **待 Owner（问题 B4）** |
| U7 | B1：无 git 基线走快照还是 `git init` | **待 Owner（问题 B1）** |
| U8 | D1–D4 方向 | **待 Owner（问题 B2）** |
| U9 | 试点 SET / UNSET | 维持 **UNSET**（问题 B3 未拍前不变） |

---

## 7. 复算方法（本文每个数字怎么来的）

```powershell
# 7.1 文件三数
Get-FileHash 'D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma' -Algorithm SHA256
Get-Item 'D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma' | Select-Object Length
(Get-Content 'D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma').Count

# 7.2 model / enum 计数
$s = Get-Content 'D:\guli\projects\book-wholesale\book-server\prisma\schema.prisma' -Raw
([regex]::Matches($s,'(?m)^model\s+(\w+)\s*\{')).Count
([regex]::Matches($s,'(?m)^enum\s+(\w+)\s*\{')).Count

# 7.3 每 model 标量/关系/唯一键/索引计数
#     按 §1.3 的分类口径逐行解析 model 体：类型命中 model 名单 → 关系（数组=反向、单值=正向），
#     否则 → 标量字段；@@unique / @@index 分别计数。
```

---

## 8. 变更记录

| 版本 | 时刻 | 变更 | 执行 |
|---|---|---|---|
| v0.1 | 2026-11-27 06:15 | 首版：静态事实成表，活库 NOT_RUN，D2 事实层收口 | 谷粒·产品 |
