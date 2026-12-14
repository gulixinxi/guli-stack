# 项目合同：LIBRETAIL

> 本文件是 taskctl 闸门读取的合同副本（`docs/projects/LIBRETAIL/CONTRACT.md`）。
> 完整合同正文见同目录 `CONTRACT-01.md`（七段：目标／不做／验收／回滚／写集／D1–D4 方向与锁死代价／未核事项）。
> 两处内容冲突时，一律以 `CONTRACT-01.md` 为准。本合同**待 Owner 签，未生效**，架构位不代签。

## 目标

在现有 `D:\guli\projects\book-wholesale` 内以模块化单体长出图书馆配能力，先跑通馆配主链路
（馆配订单 → 采购/到货 → 批次入库 → 批次分配/出库 → 应收草稿），后接零售；一份图书主数据、
馆配批次池与零售池分开建账、互不占用，出库带订单类型与批次号，结算按馆配应收／零售实收／
供应商应付分三本账记。

完成判定为五件可机器核验的事：两池隔离互不串账、馆配出库缺批次号或订单类型即拒绝且无库存副作用、
订单行到批次到流水到应收草稿沿引用链可追溯、MARC 只从主数据下发且字段不全即拒绝、结算差异落差异单不改原单。
本轮（LIB-G0）只做事实与决策落位，不写业务代码、不建库、不改 `book-wholesale` 任何文件。

## 成功判定

- Owner 在 `CONTRACT-01.md` 上签署，且 D1–D4 四项各有方向（当前四项均为方向假设，标「待 Owner 签」）。
- `book-wholesale` 有可回滚基线（快照或 Git，按 B1 决定），备份路径、sha256、恢复命令均已记录并可实跑。
- BASELINE 有表行数、库存汇总、采购/到货样本，每项数字带来源与采样时刻；活库不通时写 NOT_RUN 并附命令与失败原文。
- 试点状态显式记录（当前 **UNSET**）。
- 独立复审 `review.json` 落地且 verdict=PASS（写审同模型不算复审；GPT 只做预审，不签 PASS）。

## 不做

- 不做独立商城前台、支付网关、物流轨迹对接、完整财务总账、SaaS 多租户计费。
- 不做零售全链路：本期不做零售订单、零售退换、会员价、促销价，只留数据边界与复用接口位。
- 不做多仓调拨；两池默认不互调，确需调拨另立调拨单，本期只留接口位。
- 不做真实支付、发票开具、第三方书目源自动同步、MARC 在线编辑器。
- 不做生产数据迁移、生产回填、生产切读；只做迁移草稿与 staging 验证。
- 不另起 libretail 仓库、不引入微服务、不换技术栈（沿用 NestJS 10 / Prisma 5 / MySQL 8 / Vue 3 / Element Plus）。
- 不在 LIB-G0 阶段改动 `book-wholesale` 的任何文件，不代 Owner 锁 D1–D4 口径，不代签合同。

## 边界与风险

- 前置依赖：Owner 定 B1（快照 vs `git init`）、B3（试点 SET/UNSET）、B4（可读活库地址）、D1–D4 方向。
- 外部账号/资质：ISBN/MARC 书目源提供方与更新频率（D3）未定；馆配与零售开票主体是否同一（D4）未定。
- 涉及数据与权限：`book-wholesale` 现状无 Organization/InventoryPool/StockMovement/LibraryBatch/SalesOrder/PriceRule/MarcRecord/Settlement 任一对象；库存真相仅 `Book.stockQty` 单整数；`book.isbn` 只有索引无唯一约束。活库 192.168.2.228:63307 当前不可达，表行数类数据全部 NOT_RUN。本机无 mysql 客户端，三处 `node_modules` 不存在，`prisma/migrations` 不存在。
- 风险：`book-wholesale` 无 Git、无 migrations，任何回滚只能走文件快照还原 + `prisma db push` 路径，不存在可回滚的 migration 记录。

## 人工介入（HITL）

- 触线条件：Owner 签署本合同；D1–D4 口径落定；对生产库执行任何 migration、回填、切读、读写开关切换；删除既有表或字段；对外发布或调用第三方书目源。
- 试试点状态未定前，Step 07（馆配主链路）不得启动。

## 负责人

- Owner：主人（待签）
- 起草：谷粒·架构（LIB-G0-03）
