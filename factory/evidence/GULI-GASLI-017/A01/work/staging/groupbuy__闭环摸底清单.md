# 团购闭环只读摸底 · 已通 / 待补分级清单（GULI-GASLI-017）

> 基线：main `e3256b1`（016 已签收）｜方法：只读通读控制器 / 服务 / 命令 / 路由 / 视图 + sqlite demo 库只读核查；**未改任何代码、未改表结构、未改演示数据**。
> 范围：居民端小程序、店主端小程序、PC 后台、成团判定服务、通知骨架、定时命令、团购六表与前端页面齐备性。
> 口径：本单为摸底报告。判为「代码小缺口」的项只记录定级，不在本单顺手修；是否排修复单由 Owner 后续拍板。

## 一、链路矩阵（loop_matrix）

| 环节 | 入口（文件·方法/路由） | 状态判定 | 说明 |
|---|---|---|---|
| 活动列表 | `GroupAppController::campaigns`（`/api/group/campaigns`） | 已通 | 公开读，在售活动列表 |
| 活动详情 | `GroupAppController::campaignShow`（`/api/group/campaigns/{id}`） | 已通 | 带已售件数、门槛、可选会员已购标识 |
| 门店主页 | `GroupAppController::storePage` | 已通 | 门店维度活动聚合 |
| 下单 | `GroupAppController::orderStore`（`/api/group/order`，member 中间件） | 骨架 + 代码小缺口 | 校验登录/活动存在/active/未过 end_at/限购/库存；生成 `order_no`、4 位 `pickup_code`；订单直置 `paid`，写 `group_payments`（demo 占位）。见 §3.1 缺口 A/B |
| 我的订单/详情 | `GroupAppController::orders / orderShow` | 已通 | 列表与只读详情；提货码仅 `formed/picked` 返回 |
| 顾客主动取消 | —— | 缺口（代码路径缺失） | 状态枚举含 `cancelled`，但无接口、无代码置该状态；口径待 HITL |
| 店主端本店订单/商品/账单 | `ShopAppController::home / orders / products / bill` | 已通 | 只读；账单读 `group_settlements` 本店近 12 期 |
| 店主端自主开团 | `ShopAppController::campaignStore`（`/shop/campaign`） | 已通（待审） | 校验 `group_on`、提货小区、商品在售、开团价 ≥ 供货价、时间合法；落 `pending`、`created_from=store`，待平台审 |
| 店主端核销 | `ShopAppController::verify`（`/shop/verify`） | 已通 | 按本店 + 提货码查单；重复提货 409、非 `formed` 409；核销置 `picked` |
| 商品库 | `GroupProductController` index/store/update/toggle/destroy | 已通 | PC 后台商品增改、上下架、删除 |
| 活动平台发/审/结 | `GroupCampaignController` store/review/close/settle | 已通 | 平台直发 `active`；门店单 review：approve→`active` / reject→`cancelled`；close 手动 ended；settle 手动触判定 |
| 成团判定 | `GroupSettleService::settle(campaignId)` / `settleDue()` | 骨架（演示记账） | 门槛比对：达标→订单 `formed`、活动 `ended`、推通知；不足→整单 `refunded` + 写 `group_refunds`（未成团）+ 推通知；判完 `ended` 防重复 |
| 定时扫期 | `SettleDueCampaigns`（`group:settle-due {--dry-run}`）；`Kernel.php:19` 每 5 分钟 `withoutOverlapping` | 骨架（生产 cron 未部署） | 本地演示态；上线前需接生产调度 |
| 订单列表/统计/提货清单 | `GroupOrderController::index / delivery` | 已通 | 按门店汇总 `formed`；统计 paid/formed/picked/refunded、GMV |
| 后台核销 | `GroupOrderController::pickup` | 代码小缺口（口径不一致） | owner/mgr 本店 `formed`→`picked`；**不校验提货码**，与店主端 `verify` 验码口径不一致（缺口 C） |
| 后台退款 | `GroupOrderController::refund` | 骨架（演示记账） | 仅 operator，`paid/formed`→`refunded`，写 `group_refunds=success`；无微信退款回调，`out_refund_no/raw` 空 |
| 打印提货单 | `GroupOrderController::printDelivery` → `delivery_print` 视图 | 已通 | `formed` 按门店→商品归拢出打印单 |
| 结算生成/确认/打款 | `GroupSettlementController::generate / confirm / pay` | 骨架（演示记账） | operator 按账期+门店去重生成；只结 `formed/picked` GMV，退款单列 `refund_amount`；佣金 `=round(gmv*rate/100,2)`；confirm/pay 均手动标记，无真实打款流水/对账 |
| 通知 | `MemberPushService::send()`：`group_formed` / `group_refund` | 骨架（后置资质） | 模板 key 已映射；未配置 AppID/Secret/模板 id、无 openid、授权 quota ≤0、拿不到 token → 记 `skipped` 日志；成功才 decrement quota 记 sent |

## 二、居民端（resident_side）

### 2.1 已通
- 活动列表、详情、门店主页读链路完整；详情返回已售件数、成团门槛、会员已购标识。
- 我的订单列表与详情只读；提货码按订单状态回传（`formed/picked` 才有）。

### 2.2 下单 `orderStore` 现有校验与落库
- 登录校验（member 中间件）；活动存在；`status=active`；未过 `end_at`；每人限购 `limit_per_user`；库存 `stock` 校验。
- 生成 `order_no`（`GB`+ymd+6 位 hex，唯一）；4 位 `pickup_code`。
- 订单直接置 `paid`；写 `group_payments`：`channel=wechat`、`status=paid`、`raw.mode=demo`，`out_trade_no/transaction_id=null`（demo 占位，非真实支付）。

### 2.3 居民端代码小缺口（本单只记录）
- **A 未校验 `start_at`**：活动未到开始时间也能下单；现有只卡 `end_at`。
- **B 无事务行锁**：库存扣减与限购判定未走 `DB::transaction` / `lockForUpdate`，并发下存在超卖风险。
- **D 无顾客主动取消入口**：`cancelled` 状态仅出现在文案标签，无接口、无代码路径置该状态；是否需要取消入口属 HITL。

## 三、店主端（shop_side）

### 3.1 已通
- 本店订单、可开团商品、本店账单只读；账单读本店近 12 期结算单。
- `campaignStore`：开团前置校验齐全（`group_on` 开关、提货小区非空、商品在售、开团价不低于 `supply_price`、起止时间合法）；提交落 `pending` 待平台审核，`created_from=store`。
- `verify`：提货码核销闭环——按本店 + 码查单，重复提货 409、非 `formed` 409，成功置 `picked`。

### 3.2 待观察
- 店主端不能自行审核自己的活动（需 PC operator `review`），符合「网点由平台招募建档开通权限」的定性。

## 四、PC 后台与结算（backend_settlement）

### 4.1 已通
- 商品库 CRUD + 上下架 + 删除。
- 活动：平台/店主直发 `active`；门店提交走 `review`（operator）；`close` 手动结束；`settle` 手动触发成团判定。
- 订单：列表 + 状态/GMV 统计 + 提货清单 delivery + 打印单 `printDelivery`。

### 4.2 骨架 · 演示记账（资金动作均本地标记，待资质）
- 成团判定后订单状态流转（paid→formed / refunded）、活动 ended、通知骨架调用齐全；但支付、退款、结算打款都是台账标记。
- 退款 `refund`：写 `group_refunds(status=success, operator=platform)`，无微信退款回调、`out_refund_no/raw` 为空。
- 结算 `generate`：按账期 + 门店去重；只结 `formed/picked` 的 GMV；`refunded` 单单列 `refund_amount`；佣金 `= round(gmv × commission_rate / 100, 2)`；`confirm`（pending→confirmed）、`pay`（confirmed→paid）为手动标记，**无真实打款流水、无对账**。
- 定时命令已注册每 5 分钟，但**生产 cron 未部署**，当前为本地演示态。

### 4.3 后台代码小缺口
- **C 核销验码口径不一致**：后台 `pickup` 不校验提货码，店主端 `verify` 校验；两处核销规则应统一（是否验码属 HITL 拍板项）。

## 五、演示库复核表（只读，sqlite，未改数）

### 5.1 行数分布

| 表 | 分布 | 备注 |
|---|---|---|
| `group_campaigns` | active 2 / ended 2 / pending 2；`created_from` store 4 / platform 2 | 共 6 |
| `group_orders` | formed 4 / refunded 3 / picked 2 / paid 1 | 共 10 |
| `group_refunds` | success 3 | 与 refunded 单对应 |
| `group_settlements` | confirmed 1 | 账期 2026-11-01 ~ 11-30 |
| `group_products` | 在售（status=1）2 个 | 图片字段均 null |
| `group_payments` | 仅 1 条 | order=10，`GB26113013C1FA`，34.5，wechat/paid，`out_trade_no/transaction_id`=NULL，`raw=demo`；历史 9 单无支付流水（seed 未补） |
| 基线参照 | customers=40、vehicles=35、pets=0、profile_extra=0、stores=6、users=15 | 自测造数收尾须回到此基线 |

### 5.2 一致性核对（无缺漏）
- 无缺 `campaign` 的孤儿订单；`paid` 单均有 payment 行；`refunded` 单均有 refund 行。
- 活动 1：门槛 100，订单 1/2/3 件数 40+30+16=86 < 100 → 退款，与 `refunded` 一致。
- 活动 2：门槛 30，件数 10+8+10+6=34 ≥ 30 → 成团，与 `formed` 一致。
- 结算单 1（store=6）：count=4、quantity=34、GMV=948.6（279+223.2+279+167.4）、rate=4.5、commission=42.69（948.6×4.5%=42.687，复算一致）、refund_amount=0、confirmed。

### 5.3 演示数据异常（E 类，数据修补，不改业务逻辑）
1. 活动 3 仍 `active`，但 `end_at` 已过（当前 2026-12-14）；订单 8/9 已 `formed` 而活动未 `ended`，状态不闭合。
2. 活动 3 门槛 20、已付 10，按成团逻辑应退款，实际却 `formed`（seed 异常）。
3. 历史订单支付流水只补了 1 条；其余 9 单无 payment 行（seed 未补，需补流水或在 seed 标注演示口径）。
4. 旧活动 `deliver_at` 为空。

### 5.4 商品现状
- id=1：海天生抽 500ml/瓶，supply 6.5，market 9.9；image null。
- id=2：清风原木卷纸 24 卷/提，supply 23.5，market 32；image null。

## 六、分级清单（gaps_classified）

### 6.1 已通（可继续使用）
活动列表/详情/门店主页；下单基础校验与订单创建；我的订单/详情；店主端订单/商品/账单只读；店主端自主开团待审；店主端提货码核销；商品库后台；活动平台发布/审核/驳回/结束；订单列表/统计/提货清单/打印；结算单生成台账与佣金复算。

### 6.2 骨架 · 演示记账（状态机/台账在位，资金动作为占位）
- 支付：`group_payments` 仅 demo 行，无真实下单/回调/订单回写。
- 退款：`group_refunds` 本地 success 标记，无真实退款链路与回调。
- 结算打款：confirm/pay 手动标记，无真实打款流水、无对账。
- 通知：模板 key 映射在位，真实下发走 skipped 日志。
- 定时扫期：命令与调度注册在位，生产 cron 未部署。

### 6.3 代码小缺口（不触资质/合同边界，是否排修复单待拍板）
- **A** 下单补 `start_at` 未开始拦截。
- **B** 下单库存/限购加事务与行锁，防并发超卖。
- **C** 后台 `pickup` 与店主端 `verify` 核销验码口径统一。
- **D** 顾客主动取消未成团订单入口（含时限/状态口径，需产品确认一期是否要）。

### 6.4 演示数据异常（E 类，另立数据修补）
- 过期 `active` 活动与 `formed` 订单状态归位；门槛/件数不闭合的种子订正；历史订单补支付流水或 seed 标注；补 `deliver_at`。

### 6.5 后置资质（合同约定，资质/商户号齐备后再评估，本批不排代码）
- F 微信支付下单、支付回调、订单回写。
- F 真实退款 `out_refund_no`、退款回调与状态回写。
- F 对账、分账 / 推广服务费打款流水。
- G 订阅消息真实下发（含 AppID/Secret/模板 id/openid/授权 quota 联调）。

### 6.6 HITL 待拍板（执行器不自行扩范围）
- H 顾客端是否开放主动取消、取消时限与状态口径。
- H 后台核销是否与店主端一致校验提货码。
- H 佣金费率口径：一店一价（现状 `stores.commission_rate`）还是按类目 / 平台统一规则。
- H 团购增值包边界、席位与套餐定价（沿用第 6 项遗留）。

## 七、边界遵守（boundary_respected）

- 本单未改任何控制器 / 服务 / 视图 / 路由代码，未新增或修改表结构，未改演示库数据。
- 未接在线支付、真实退款、对账、分账、分销佣金；维持线下记账、demo 占位。
- 未接短信真实服务商、企微 ISV、小程序订阅消息真实下发。
- 未动会员端 uni-app 档案结构；未动信息线 Fresns；两线无内容互推、无账号互通。
- 6.3 代码小缺口仅记录与定级，未在本单实现；6.5 后置项未提前排进本期代码单。
- 备注：README 中 `123456` 固定码出自 `AgriController::DEMO_CODE`（信息线农品遗留，路由保留留档），**不是**会员端缺陷；会员固定码已删除，两处勿混。
