{"finding_id":"DEMAND-001","verdict":"accept","reason":"依据成立且不依赖未确认项：§3.2 不做零售订单与 §8.1 断言口径冲突可由夹具用例隔离验证","evidence_anchor":"§3.2「不做零售订单、零售退换、会员价、促销价」；§8.1 库存不串","fact_conflict":"none","executable":"pass"}
{"finding_id":"DEMAND-002","verdict":"needs-owner","reason":"依赖 D2 未确认项：PRD §4.6 明列 D2 为 Owner 待定，本条要 Owner 先定补字段还是另立关联","evidence_anchor":"§5.3 步骤2「采购单带 order_type=LIBRARY 和 batch_no 占位」；§9 D2","fact_conflict":"none","executable":"partial"}
{"finding_id":"DEMAND-003","verdict":"accept","reason":"原文依据成立：§5.2 预占与出库都写负数流水，§8.2 又定余额=入-出，结转口径未定义，验收可机器判","evidence_anchor":"§5.2 allocated/outbound；§8.2 批次强约束","fact_conflict":"none","executable":"pass"}
{"finding_id":"DEMAND-004","verdict":"needs-owner","reason":"依赖 D3 未确认项：样例级可先验，但试点可下发的发布门槛须 Owner 定书目源","evidence_anchor":"§4.5 书目源依赖；§8.4 MARC 可下发；§9 D3","fact_conflict":"none","executable":"partial"}
{"finding_id":"DEMAND-005","verdict":"needs-owner","reason":"取消入本期可执行，但退货是否入本期属产品范围选择，须 Owner 定","evidence_anchor":"§5.1 取消规则；§5.2「returned(可选)」；§6.2 权限矩阵","fact_conflict":"none","executable":"partial"}
{"finding_id":"DEMAND-006","verdict":"accept","reason":"原文依据成立：§3.1 折扣口径占位、§6.1 有 price_snapshot 无来源定义，缺失即阻断可机器判","evidence_anchor":"§3.1 第6条；§6.1 SalesOrderLine；§8.5 应收可对平","fact_conflict":"none","executable":"pass"}
{"finding_id":"DEMAND-007","verdict":"accept","reason":"原文依据成立：§8.3 要求每跳 ref_type+ref_id，§6.1 仅 StockMovement 明列，逐跳列键可执行","evidence_anchor":"§8.3 单据可追溯；§6.1 核心对象","fact_conflict":"none","executable":"pass"}
{"finding_id":"BOUNDARY-001","verdict":"needs-owner","reason":"分批到货与一单多批次属业务规则选择（对图书馆客户能否分批交付），须 Owner 定","evidence_anchor":"§5.1 订单状态链；§5.3 步骤3-4；§6.1 SalesOrderLine 单 batch_id","fact_conflict":"none","executable":"partial"}
{"finding_id":"BOUNDARY-002","verdict":"needs-owner","reason":"取消生效点与释放重试可设计，但出库后退货边界属本期范围，须 Owner 定","evidence_anchor":"§5.1 取消规则；§5.2 returned；§6.2 权限矩阵","fact_conflict":"none","executable":"partial"}
{"finding_id":"BOUNDARY-003","verdict":"accept","reason":"原文依据成立：§6.1 池键四维、§8.2 只覆盖缺 batch_id 与订单类型错，维度不匹配四类负例可机器判","evidence_anchor":"§3.1 第3条 InventoryPool 池键；§8.2 批次强约束","fact_conflict":"none","executable":"pass"}
{"finding_id":"BOUNDARY-004","verdict":"accept","reason":"依据成立且可独立执行：并发争用同一批次与预占结转是可机器判的独立断言，不与 DEMAND-003 重叠","evidence_anchor":"§5.2 available/allocated/outbound；§7 批次余额不足；§8.2","fact_conflict":"none","executable":"pass"}
{"finding_id":"BOUNDARY-005","verdict":"accept","reason":"原文依据成立：§6.1 LibraryBatch/StockMovement 无 org_id、§6.2 按 org_id+role 判定、§8.6 只测订单库存，可执行","evidence_anchor":"§6.1 核心对象；§6.2 权限矩阵；§8.6 权限隔离","fact_conflict":"none","executable":"pass"}
{"finding_id":"BOUNDARY-006","verdict":"accept","reason":"原文依据成立：§7 只写去重返回原结果、§8.7 只数流水条数，幂等作用域与中断恢复可判","evidence_anchor":"§7 同一到货单重复提交；§8.7 幂等","fact_conflict":"none","executable":"pass"}
{"finding_id":"BOUNDARY-007","verdict":"needs-owner","reason":"带差异草稿能否关单与结算属金额放行口径，须 Owner 定，判定项本身可执行","evidence_anchor":"§5.1 closed；§7 应收与订单行不一致；§8.5","fact_conflict":"none","executable":"partial"}
{"finding_id":"BOUNDARY-008","verdict":"accept","reason":"依据成立：§7 迁移失败要求回滚 migration，与同节回滚原则及无 migrations 的现状冲突，回滚须落命令","evidence_anchor":"§7 迁移失败行；§7 回滚原则；§4.7 无 migrations 事实","fact_conflict":"§7「回滚 migration」与 §4.7 无 migrations、§7 只回滚代码/配置原则 直接冲突","executable":"partial"}
{"finding_id":"BOUNDARY-009","verdict":"needs-owner","reason":"依赖 D2 未确认项：字段能力未定时的停止条件须随 D2 口径一起定","evidence_anchor":"§4.6 D1–D4 待确认；§5.3 步骤2-3；§9 D2","fact_conflict":"none","executable":"partial"}
{"finding_id":"BOUNDARY-010","verdict":"accept","reason":"原文依据成立且不依赖 D3：§4.5 限定无源只做骨架、§7 只覆盖字段不全，三种情形可分别机器判","evidence_anchor":"§4.5；§7 MARC 字段不完整；§8.4 MARC 可下发","fact_conflict":"none","executable":"pass"}
{"finding_id":"ACCEPTANCE-001","verdict":"accept","reason":"依据成立：§8.1 只验零售动馆配、漏馆配动零售，断言可假通过，双向扣减可机器判","evidence_anchor":"§1.1 第1条；§3.2；§8.1 库存不串","fact_conflict":"none","executable":"pass"}
{"finding_id":"ACCEPTANCE-002","verdict":"accept","reason":"依据成立：§8.2 以通用 4xx 判拒、未断言无库存副作用，逐项错误码加前后余额可机器判","evidence_anchor":"§8.2 批次强约束；§7 出库缺 batch_id 行","fact_conflict":"none","executable":"pass"}
{"finding_id":"ACCEPTANCE-003","verdict":"reject","reason":"重复项：逐跳 ref_type+ref_id 的取证与对照已含在 DEMAND-007 的 acceptance 内，无新增独立判据","evidence_anchor":"§8.3；§6.1（与 DEMAND-007 同源）","fact_conflict":"none","executable":"partial"}
{"finding_id":"ACCEPTANCE-004","verdict":"accept","reason":"依据成立：§8.4 只查 READY、§6.1 的 sha256 未定义核验对象，导出产物与复算可判且不依赖 D3","evidence_anchor":"§3.1 第2条 MarcRecord sha256；§7；§8.4","fact_conflict":"none","executable":"pass"}
{"finding_id":"ACCEPTANCE-005","verdict":"accept","reason":"依据成立：§8.6 只点名订单与库存，未覆盖按批次/ISBN 查询与无授权管理员，403 加不留数据可判","evidence_anchor":"§3.1 第8条只读查询；§6.2 权限矩阵；§8.6 权限隔离","fact_conflict":"none","executable":"pass"}
{"finding_id":"ACCEPTANCE-006","verdict":"accept","reason":"依据成立：§8.7 只数流水条数、§7 只写返回原结果，重放与同键异内容的证据项可机器判","evidence_anchor":"§7 同一到货单重复提交；§8.7 幂等","fact_conflict":"none","executable":"pass"}
{"finding_id":"ACCEPTANCE-007","verdict":"accept","reason":"依据成立：§7 已定义余额不足行为但 §8 未列为用例，三类拒绝后状态与占用可机器判","evidence_anchor":"§7 批次余额不足行；§5.3 步骤4；§8.2","fact_conflict":"none","executable":"pass"}
{"finding_id":"ACCEPTANCE-008","verdict":"accept","reason":"依据成立：§8.5 只有公式、§7 仅列 variance_ref，独立算总额与读回前后值可机器判","evidence_anchor":"§5.3 步骤6；§7 应收与订单行不一致；§8.5 应收可对平","fact_conflict":"none","executable":"pass"}
{"finding_id":"ACCEPTANCE-009","verdict":"reject","reason":"重复项：回填中断、双写单边失败、旧路径预期与对账明细已含在 BOUNDARY-008 的 acceptance 内","evidence_anchor":"§7 迁移失败行；§8.8 迁移安全（与 BOUNDARY-008 同源）","fact_conflict":"none","executable":"partial"}

以上 26 条已逐条判定，与验收位此前的口径有 4 处不同，先说明差异再交合同证据。

差异四条：DEMAND-001、ACCEPTANCE-001 我判 accept——两条 acceptance 都自带「只用夹具、只计数据隔离、不算链路已验证」的退路，不依赖零售订单也不依赖 D1–D4，可直接机器判，故不必上 Owner；BOUNDARY-004 我判 accept——它比 DEMAND-003 多出并发争用同一批次的独立断言，可单独执行，不属重复；BOUNDARY-007 我判 needs-owner——带差异草稿能否关单结算是金额放行口径，属 Owner 判断，不是纯技术项。ACCEPTANCE-003、ACCEPTANCE-009 我判 reject，与验收位一致，属同一问题的重复表述。

合同已落盘，等 Owner 签，不代签、不锁 D1–D4 口径。

证据（LIB-G0-03 合同）

改动的文件
- `docs/projects/LIBRETAIL/CONTRACT-01.md` — 14750 B / 198 行 / sha256 CCADDE464A7A9F16B75F987598F3F8253C99C9059D3046DBA1145D55C9294E66（七段：目标、不做、验收、回滚、写集、D1–D4 方向与锁死代价、未核事项）
- `docs/projects/LIBRETAIL/CONTRACT.md` — 3977 B / 51 行 / sha256 4BCD1F4D2D262EF6BFB1849B2A2D3FDE705EC6C299ABF3251FB7A5ABF896DBD8（taskctl 闸门副本）
- `evidence/LIB-G0-03/A01/g0-contract-facts.md` — 3492 B / 52 行 / sha256 44D084EC3C5F0475B97580D92C8AF6D9323CB98DFE788777F51AA55B8662B61F

命令与输出
- `Get-FileHash -Algorithm SHA256 CONTRACT-01.md CONTRACT.md` → 上面两个 hash，与表中一致
- `python scripts/taskctl.py contract --project LIBRETAIL` → `[OK] 合同已存在（未改动）: docs/projects/LIBRETAIL/CONTRACT.md`
- `git status --porcelain -- docs/projects/LIBRETAIL evidence/LIB-G0-03` → `?? docs/projects/LIBRETAIL/` `?? evidence/LIB-G0-03/`（仅新增，未改他人文件）

要点
- 回滚写成命令：robocopy 快照还原、`prisma db push` 结构回退、mysqldump/mysql 备份恢复；全文无「回滚 migration」，因为 book-wholesale 无 prisma/migrations。
- D1–D4 各给方向假设 + 锁死代价，全部标「待 Owner 签」；D2 静态事实已核：purchase_order / purchase_order_item 均无 order_type 与 batch_no。
- 试点状态记 UNSET；本机无 mysql 客户端、三处 node_modules 不存在、活库不通，均进「未核事项」，未编数字。

卡点：B1（快照 vs git init）、B3（试点 SET/UNSET）、B4（可读活库地址）与 D1–D4 方向，仍要主人拍；签之前合同不生效，`review.json` 也等独立复审者出，我不自签。