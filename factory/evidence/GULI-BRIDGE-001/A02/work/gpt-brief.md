# GPT 工单规格：供货方 / 求购方两视角原型视图规格（GULI-BRIDGE-001）

> 本文件是派给 GPT Bot 的事实源与切分边界。你只产出 **supply（供货方）** 与 **demand（求购方）** 两个视角的视图规格 JSON；代办视角、HTML 骨架、CSS 样式、状态机与最终合并由本机（豆包）完成，你不要写。

## 1. 背景

信息线自营小程序「谷粒桥信息」，Fresns 壳（Laravel）+ uniapp 前端，仅测试站 gl123-test。开工前要走查三视角原型。现版原型被 Owner 指出四个维度都要校准：视角划分与流程、布局与视觉、字段与业务口径、信息架构。你负责把供货、求购两视角按下面的真实表与口径重新梳理成结构化规格。

## 2. 真实数据锚点（来自阶段 0 只读盘点，禁止编造表外字段）

### 2.1 原生帖信息流 `fs_posts`（供货 / 求购 / 农友动态）
- 字段：`user_id`、`group_id`(分组)、`title`、`content`、`more_info`(json)、地理标签、计数、`permissions`。
- 分组 `fs_groups`：17 水果供货、18 蔬菜供货、19 大宗供货、20 采购求购、21 农资农具、22 场地流转、23 农友圈。
- 方向字段待补：推荐写 `more_info.post_type`，取值 `supply`(供应) / `demand`(求购) / `dynamic`(动态)。
- 信息流接口：`GET /api/you-ran-api/waterlist`。

### 2.2 行情大厅 `fs_market_quotes`（纯比价）
- 字段：`category_id`、`title`、`city`/`region_adcode`/`region_name`、`price`、`unit`、`source`、`phone`、`agent_name`/`agent_phone`/`agent_org`。
- **硬口径：行情纯比价，前台不留电话、不可拨号**；`phone` 与代发字段在行情卡上一律不展示。
- 接口：`GET /api/marketquote/hall`、`GET /api/marketquote/category/{id}`、`POST /api/marketquote/quotes`、`GET /api/marketquote/my-quotes`。

### 2.3 农场基地 `fs_farms`
- 字段：`name`、`category_id`/`main_categories`(json)、`supply_periods_json`、`long_supply`、`in_supply`、`region_adcode`/`region_name`/`village`、`phone`、`agent_*`、`intro`、`cover`、`images_json`、`video_url`、`status`、`likes`/`views`。
- 联系规则：货主电话优先、代发人电话备选。
- 接口：`GET /api/farm/farms`、`GET /api/farm/my-farms`、`POST /api/farm/farms`。

### 2.4 拼单拼车 `fs_activitys` + 报名 `fs_activityapplys`
- 字段：`title`/`content`/`filelist`(json)、`category`、经纬度/`place`、`region_adcode`/`region_name`、`playtimefrom`/`playtimeto`、`applynumber`、`phone`、`agent_*`。
- **硬口径：活动仅报名登记，不在线支付、不成团、不下单**；`refund`/`share` 是旧支付残留，不在原型出现。
- 接口：`GET /api/activity/activityList`、`GET /api/activity/activityInfo?aid=`、`POST /api/activity/activityApply`、`POST /api/activity/addActivity`。

### 2.5 货源台账 `fs_offers`：后端在、前端不单独做大厅，留作台账备用，原型不设独立大厅入口。

### 2.6 账号身份现状
- 无经营身份字段；`fs_roles`/`fs_user_roles` 是 Fresns 权限组（管理员/封禁/待审/普通用户），**不是**供货/求购/代办身份，不可复用。
- 身份偏好落点待拍板：推荐独立偏好表（`active_role`、`role_tags`、`region_adcode`、`category_ids`）；原型只需体现视角偏好，不体现权限。

## 3. 五菜单（底部 tab，固定，不要改）

首页 `home` ｜ 新商机 `resource`（资源中心：基地 / 行情 / 拼单拼车三大厅）｜ 发布 `publish` ｜ 消息 `message` ｜ 我的 `mine`。

## 4. 两视角定义

- **供货方 supply**：农户 / 货主 / 基地主。发货源帖、报价、登记基地、发分货。默认流供应优先；首屏突出「我有货 / 发报价 / 登记基地」。
- **求购方 demand**：采购 / 商贩。发求购帖、看行情比价。默认流求购 + 行情优先；首屏突出「找货 / 发求购 / 行情大厅」。
- 视角只影响默认排序、默认筛选与快捷入口，**不授予后台权限**。

## 5. 红线（违反即退回）

1. 不出现在线支付、下单、成团、购物车、会员购买、钱包、推广充值入口。
2. 行情卡不展示电话、不可拨号；货源 / 基地 / 活动卡可联系，货主电话优先、代发备选。
3. 不写库表中不存在的字段；拿不准的字段填 `null`，不要编造价格、门店名、电话。
4. 不做代办视角；不输出代办的入口、聚合或表单。
5. 价格只做示例区间或面议标注，不承诺收购价 / 售价。

## 6. 回传 JSON 结构（只回这一个 JSON，不要代码块标记、不要解释）

顶层字段：`task_id`、`supply`、`demand`、`open_questions`。

每个视角对象结构：

```
{
  "label": "供货方 | 求购方",
  "home_default": "supply | demand | all",          // 首页默认信息流方向
  "entries": [                                      // 首屏金刚区快捷入口（3 个左右）
    {"icon": "emoji", "label": "入口名", "route": "前端页面路径或 #", "table": "落点表或 null"}
  ],
  "feed_tabs": [ {"key": "all|supply|demand", "label": "全部|供应|求购"} ],
  "publish_types": [                                // 发布分流类型（按视角取舍）
    {"key": "supply-post|demand-post|quote|farm|activity", "name": "类型名", "desc": "一句话说明", "table": "落点表", "fields": ["表单字段1", "字段2"]}
  ],
  "mine": ["我的页聚合项1", "聚合项2"],
  "cards": [                                        // 首屏示例卡片 2-3 张，用于定 UI
    {"kind": "post|quote|farm|activity", "title": "标题", "region": "地区", "meta": "副标题/数量/时间", "contact": "owner|agent|none"}
  ],
  "notes": ["本视角走查批注：对应表/接口、现状缺口"]
}
```

`open_questions`：列出仍需 Owner 拍板、原型只能占位的口径项（如身份最终命名、必填字段、信息过期时长、联系方式脱敏策略）。

## 7. 参考文件（可读，绝对路径）

- 盘点底稿：`D:\guli\projects\gl123\docs\2026-12-01-阶段0-身份字段与四域映射底稿.md`
- 决策备忘：`D:\guli\projects\gl123\docs\2026-12-01-阶段0-开工前决策项细化与推荐.md`
- 现版原型（待校准）：`D:\guli\projects\gl123\docs\prototype\guli-bridge-roles-prototype.html`
