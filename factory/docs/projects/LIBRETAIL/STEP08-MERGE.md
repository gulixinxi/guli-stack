# Step 08 交叉复核合并表

- PRD：`PRD-LIBRETAIL-PILOT-01`，source_hash `b99e219035ca98c8da0f17b9f8cbc75ae495fb8cf4989b82a06fc75130ce2f01`
- 验收位：`STEP08-REVIEW-VERIFY.md`，26 条，SHA256 `F07916718173C3225270EFA32D9D55E5DC1F0A56D0275A8866F5A68B11F9BE41`
- 架构位：`STEP08-REVIEW-ARCH.md`，26 条，SHA256 `CC286DB5417513DDE228F985CAC386667365658845A6C377D40E8889EDE712E8`
- 合并：accept 14 / reject 2 / needs-owner 10
- Owner 决策组：7 个；覆盖 10 条

合并规则：两方同判则沿用；任一方不同判则进 `needs-owner`。`reject` 只用于重复项，保留主证据，不单列验收。

## 逐条结论

| ID | 严重度 | 验收位 | 架构位 | 合并 | 理由 | decisionKey |
|---|---|---|---|---|---|---|
| ACCEPTANCE-001 | major | needs-owner | accept | **needs-owner** | 验收：依据成立：§8.1 只验零售动馆配、漏馆配动零售；零售出库入口未定，夹具是否计链路须由 Owner 决定。；架构：可执行类：§8.1 两项断言在零售未扣减时也会通过，双向扣减加前后余额可机器判 | D-RETAIL-OUTBOUND-SCOPE |
| ACCEPTANCE-002 | major | accept | accept | **accept** | 可执行类：§8.2 以通用 4xx 判拒、未断言无副作用，逐项业务错误加前后余额可机器判 | - |
| ACCEPTANCE-003 | minor | reject | reject | **reject** | 重复类：逐跳引用对取证与对照已含在 DEMAND-007 的验收内，无独立增量 | - |
| ACCEPTANCE-004 | major | accept | accept | **accept** | 可执行类：§8.4 只查 READY、§6.1 的 sha256 未定义核验对象，导出产物与复算可判，不依赖 D3 | - |
| ACCEPTANCE-005 | major | accept | accept | **accept** | 可执行类：§8.6 只点名订单与库存，未覆盖按批次/ISBN 查询与无授权管理员，403 加无数据可判 | - |
| ACCEPTANCE-006 | major | accept | accept | **accept** | 可执行类：§8.7 只数流水条数，余额只变一次、状态只推进一次、批次不重复创建均可读回断言 | - |
| ACCEPTANCE-007 | minor | accept | accept | **accept** | 可执行类：§7 已定余额不足行为但 §8 未列用例，三类拒绝后状态与占用可机器判 | - |
| ACCEPTANCE-008 | minor | accept | accept | **accept** | 可执行类：§8.5 只有公式、§7 仅列 variance_ref，独立算总额与读回前后值可机器判 | - |
| ACCEPTANCE-009 | major | reject | reject | **reject** | 重复类：回填中断、双写单边失败、旧路径预期与对账粒度已含在 BOUNDARY-008 验收内 | - |
| BOUNDARY-001 | major | needs-owner | needs-owner | **needs-owner** | 依据成立：状态机无分批推进条件，订单行只有单个 batch_id；是否支持分批到货属范围选择，须由 Owner 决定。 | D-BATCH-SPLIT-SCOPE |
| BOUNDARY-002 | major | needs-owner | needs-owner | **needs-owner** | 依据成立：取消后状态与释放失败后重试未定义；取消/退货是否本期属产品选择，须由 Owner 决定后才能判。 | D-CANCEL-RETURN-SCOPE |
| BOUNDARY-003 | major | accept | accept | **accept** | 可执行类：§6.1 池键四维、§8.2 只覆盖缺批次与订单类型错，维度不匹配四类负例可机器判 | - |
| BOUNDARY-004 | major | reject | accept | **needs-owner** | 验收：与 DEMAND-003 同一预占结转问题，判据重复无新增；并发抢批在 PRD 无原文，不能独立执行。；架构：可执行类：§7 余额不足须拒绝，§5.2 预占口径未定；并发抢批为独立场景，可单独立用例 | D-B4-CONCURRENCY-FINDING |
| BOUNDARY-005 | major | accept | accept | **accept** | 可执行类：§6.1 LibraryBatch/StockMovement 未列 org_id、§6.2 按 org_id+role 判定，归属判定用例可机器判 | - |
| BOUNDARY-006 | major | accept | accept | **accept** | 可执行类：§7 只写去重返回原结果、§8.7 只数条数，幂等作用域与中断恢复可判定 | - |
| BOUNDARY-007 | minor | accept | needs-owner | **needs-owner** | 验收：依据成立：§5.1 closed=已生成应收草稿，§7 差异只写差异单；差异下状态与草稿可读回比对。；架构：依赖 Owner 放行口径：带差异草稿能否关单结算属金额放行规则，PRD 未定 | D-VARIANCE-CLOSE-SETTLE |
| BOUNDARY-008 | major | accept | accept | **accept** | 可执行类：§7 迁移失败行与同节回滚原则自相矛盾，且与 §4.7 无 migrations 事实冲突，须落命令 | - |
| BOUNDARY-009 | minor | needs-owner | needs-owner | **needs-owner** | 依据成立：主链路依赖采购单两字段，D2 未确认；停在哪一步属 D2 待定项，须由 Owner 决定。 | D-D2-PURCHASE-FIELDS |
| BOUNDARY-010 | minor | accept | accept | **accept** | 可执行类：§4.5 限定无源只做骨架、§7 只覆盖字段不全，三种情形可分别验收，不依赖 D3 答案 | - |
| DEMAND-001 | major | needs-owner | accept | **needs-owner** | 验收：依据成立，但PRD自身冲突：§3.2 不做零售订单，§8.1 又要求验收零售出库；验收入口须由 Owner 决定。；架构：可执行类：§3.2 与 §8.1 口径冲突确有原文，夹具写流水的验收入口不依赖本期不做项 | D-RETAIL-OUTBOUND-SCOPE |
| DEMAND-002 | major | needs-owner | needs-owner | **needs-owner** | 依据成立：§5.3 要求采购单带两字段，D2 却称待定；字段与批次占位关联须由 Owner 决定后才能验。 | D-D2-PURCHASE-FIELDS |
| DEMAND-003 | major | accept | accept | **accept** | 可执行类：§5.2 预占与出库都写负数流水、§8.2 定余额=入-出，结转口径未定义，验收可机器判 | - |
| DEMAND-004 | major | needs-owner | needs-owner | **needs-owner** | 依据成立：§8.4 列可下发，但 D3 书目源未确认；发布门槛须由 Owner 决定，样例级验收可先跑。 | D-D3-MARC-RELEASE |
| DEMAND-005 | minor | needs-owner | needs-owner | **needs-owner** | 依据成立：§5.2 退货标可选，§6.2 权限矩阵无取消/退货行；哪些动作入本期属产品范围，须由 Owner 决定。 | D-CANCEL-RETURN-SCOPE |
| DEMAND-006 | minor | accept | accept | **accept** | 可执行类：§3.1 折扣口径占位、§6.1 仅有 price_snapshot，快照形成时点与缺失阻断可机器判 | - |
| DEMAND-007 | minor | accept | accept | **accept** | 可执行类：§8.3 要求每跳有引用对，§6.1 仅在 StockMovement 明列，逐跳列键可查可判 | - |

## 需要 Owner 裁决的条目

### ACCEPTANCE-001 · D-RETAIL-OUTBOUND-SCOPE

- 原文锚点：§1.1 第1条；§3.2；§8.1 库存不串
- 建议验收：对同一 ISBN 分别验证馆配和零售扣减；保留按池键查询的前后余额、预期扣减量和新增流水。每次只允许目标池按指定数量减少，其他池余额和流水不变。若零售侧只用夹具，证据只计为数据隔离，不计为零售出库链路已验证。
- 合并理由：验收：依据成立：§8.1 只验零售动馆配、漏馆配动零售；零售出库入口未定，夹具是否计链路须由 Owner 决定。；架构：可执行类：§8.1 两项断言在零售未扣减时也会通过，双向扣减加前后余额可机器判

### BOUNDARY-001 · D-BATCH-SPLIT-SCOPE

- 原文锚点：§5.1 procuring→received→allocated；§6.1 SalesOrderLine 仅 batch_id
- 建议验收：用“订 10 册、先到 6 册、再到 4 册”验证各步状态、批次归属和可出库数量。若不支持分批，明确拒绝条件和恢复入口；不得在未满足分配条件时推进到 `shipped`。
- 合并理由：依据成立：状态机无分批推进条件，订单行只有单个 batch_id；是否支持分批到货属范围选择，须由 Owner 决定。

### BOUNDARY-002 · D-CANCEL-RETURN-SCOPE

- 原文锚点：§5.1 取消规则；§5.2 returned；§6.2 权限矩阵
- 建议验收：验证取消成功后不能再出库，重试不会重复释放，释放失败时不会显示取消已完成。若本期支持退货，明确操作权限并验证仅回原池；若不支持，明确拒绝且不改库存。
- 合并理由：依据成立：取消后状态与释放失败后重试未定义；取消/退货是否本期属产品选择，须由 Owner 决定后才能判。

### BOUNDARY-004 · D-B4-CONCURRENCY-FINDING

- 原文锚点：§5.2 available/allocated/outbound；§8.2（并发无锚点）
- 建议验收：入库 10 册、预占 6 册时，可分配量为 4 册；出库后实物余额为 4 册，不再多扣 6 册。另验两个订单各抢 6 册时不超分配，失败请求不留下部分占用。
- 合并理由：验收：与 DEMAND-003 同一预占结转问题，判据重复无新增；并发抢批在 PRD 无原文，不能独立执行。；架构：可执行类：§7 余额不足须拒绝，§5.2 预占口径未定；并发抢批为独立场景，可单独立用例

### BOUNDARY-007 · D-VARIANCE-CLOSE-SETTLE

- 原文锚点：§5.1 closed；§5.3 步骤6；§7 应收差异；§8.5
- 建议验收：分别验证对平与不对平时的订单状态、草稿状态和结算权限；差异路径保留原单金额，重复请求不产生重复草稿或差异单。
- 合并理由：验收：依据成立：§5.1 closed=已生成应收草稿，§7 差异只写差异单；差异下状态与草稿可读回比对。；架构：依赖 Owner 放行口径：带差异草稿能否关单结算属金额放行规则，PRD 未定

### BOUNDARY-009 · D-D2-PURCHASE-FIELDS

- 原文锚点：§5.3 步骤2–3；§9 D2
- 建议验收：字段能力未确认且无已确认的替代关联时，流程明确阻断，不把订单标为已成功下采购单，也不按 ISBN 猜测目标批次或库存池。
- 合并理由：依据成立：主链路依赖采购单两字段，D2 未确认；停在哪一步属 D2 待定项，须由 Owner 决定。

### DEMAND-001 · D-RETAIL-OUTBOUND-SCOPE

- 原文锚点：§8.1「零售出库后 LIB_BATCH.balance_qty 不变」；§3.2「不做零售订单」
- 建议验收：指明不依赖本期新增零售订单的验收入口及其字段要求；验证零售扣减只改变零售池。若只能用测试夹具写入流水，明确该用例只验证数据隔离，不把它作为零售出库链路已验证的证据。
- 合并理由：验收：依据成立，但PRD自身冲突：§3.2 不做零售订单，§8.1 又要求验收零售出库；验收入口须由 Owner 决定。；架构：可执行类：§3.2 与 §8.1 口径冲突确有原文，夹具写流水的验收入口不依赖本期不做项

### DEMAND-002 · D-D2-PURCHASE-FIELDS

- 原文锚点：§5.3 步骤2「采购单带 order_type=LIBRARY 和 batch_no 占位」；§9 D2
- 建议验收：明确采购到收货所依赖的字段或关联方式，并用一笔订单验证采购需求、采购单、收货单和实际入库批次能正确关联，不依赖未确认的字段能力。
- 合并理由：依据成立：§5.3 要求采购单带两字段，D2 却称待定；字段与批次占位关联须由 Owner 决定后才能验。

### DEMAND-004 · D-D3-MARC-RELEASE

- 原文锚点：§4.5「没有可用书目源时只做适配器骨架，不宣称 MARC 可下发」；§8.4；§9 D3
- 建议验收：分开定义样例验收和试点下发验收；样例覆盖完整与缺字段记录。只有确认试点可用来源，并验证从主数据到导出的链路后，才记为试点可下发。
- 合并理由：依据成立：§8.4 列可下发，但 D3 书目源未确认；发布门槛须由 Owner 决定，样例级验收可先跑。

### DEMAND-005 · D-CANCEL-RETURN-SCOPE

- 原文锚点：§5.1 取消规则；§5.2「returned(可选)」；§6.2 权限矩阵
- 建议验收：每个纳入动作都有执行角色、权限和预期状态；覆盖取消后释放占用与无权操作被拒绝。若退货不在本期，明确出库后退货请求的处理边界，不把未交付流程写成可用路径。
- 合并理由：依据成立：§5.2 退货标可选，§6.2 权限矩阵无取消/退货行；哪些动作入本期属产品范围，须由 Owner 决定。

## 重复项（reject）

- `ACCEPTANCE-003`：重复类：逐跳引用对取证与对照已含在 DEMAND-007 的验收内，无独立增量
- `ACCEPTANCE-009`：重复类：回填中断、双写单边失败、旧路径预期与对账粒度已含在 BOUNDARY-008 验收内
