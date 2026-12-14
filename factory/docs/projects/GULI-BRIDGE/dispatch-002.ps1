$ErrorActionPreference = 'Stop'
Set-Location 'D:\guli\projects\guli-factory'

$req = @'
【任务】为谷粒桥信息小程序原型，产出 supply（供货方）、demand（求购方）两个视角的视图规格 JSON。事实源已在下面内联，不要读写文件系统、不要调用其他 Bot、不要扩散话题。

【真实表锚点（来自测试站只读盘点，禁止编造表外字段；拿不准填 null）】
1. 原生帖 fs_posts：user_id / group_id / title / content / more_info。分组：17 水果供货、18 蔬菜供货、19 大宗供货、20 采购求购、21 农资农具、22 场地流转、23 农友圈。方向字段 more_info.post_type 取值 supply(供应) / demand(求购) / dynamic(动态)。信息流接口 GET /api/you-ran-api/waterlist。
2. 行情 fs_market_quotes：category_id / title / city / region_adcode / region_name / price / unit / source / phone / agent_name / agent_phone / agent_org。纯比价，前台不留电话、不可拨号。接口 GET /api/marketquote/hall、GET /api/marketquote/category/{id}、POST /api/marketquote/quotes、GET /api/marketquote/my-quotes。
3. 基地 fs_farms：name / main_categories(json) / supply_periods_json / long_supply / in_supply / region_adcode / region_name / village / phone / agent_* / intro / cover / images_json / video_url / status / likes / views。联系规则：货主电话优先、代发人电话备选。接口 GET /api/farm/farms、GET /api/farm/my-farms、POST /api/farm/farms。
4. 拼单拼车 fs_activitys：title / content / filelist(json) / category / place / region_adcode / region_name / playtimefrom / playtimeto / applynumber / phone / agent_*。仅报名登记，不在线支付、不成团、不下单。接口 GET /api/activity/activityList、GET /api/activity/activityInfo?aid=、POST /api/activity/activityApply、POST /api/activity/addActivity。
5. 台账 fs_offers：后端在、前端不单独做大厅，原型不设独立大厅入口。
6. 身份现状：无经营身份字段；fs_roles / fs_user_roles 是 Fresns 权限组，不可复用为供货/求购/代办身份。身份只影响默认流、筛选与入口，不授予后台权限。

【五菜单（固定，不要改）】home 首页 ｜ resource 新商机（资源中心：基地 / 行情 / 拼单拼车三大厅）｜ publish 发布 ｜ message 消息 ｜ mine 我的。

【视角定义】
- supply 供货方：农户 / 货主 / 基地主。发货源帖、报价、登记基地、发分货。默认流供应优先；首屏突出「我有货 / 发报价 / 登记基地」。
- demand 求购方：采购 / 商贩。发求购帖、看行情比价。默认流求购 + 行情优先；首屏突出「找货 / 发求购 / 行情大厅」。

【红线（违反即退回）】
1. 不出现在线支付、下单、成团、购物车、会员购买、钱包、推广充值入口。
2. 行情卡不展示电话、不可拨号；货源 / 基地 / 活动卡可联系，货主(owner)优先、代发(agent)备选。
3. 不写库表中不存在的字段；不编造价格、门店名、电话；价格只写示例区间或面议标注。
4. 不做代办视角；不输出代办的入口、聚合或表单。
5. 只回一个 JSON，不要代码块标记、不要解释寒暄。

【回传 JSON 结构】
顶层字段：task_id、supply、demand、open_questions。
每个视角对象：
- label：视角中文名
- home_default：supply | demand | all（首页默认信息流方向）
- entries：首屏金刚区快捷入口 3 个左右，每项 {icon(emoji), label, route(页面路径或 #), table(落点表或 null)}
- feed_tabs：顶部筛选标签 [{key: all|supply|demand, label}]
- publish_types：发布分流类型（按视角取舍），每项 {key: supply-post|demand-post|quote|farm|activity, name, desc, table, fields[表单字段]}
- mine：我的页聚合项字符串数组
- cards：首屏示例卡片 2-3 张，每项 {kind: post|quote|farm|activity, title, region, meta, contact: owner|agent|none}
- notes：本视角走查批注（对应表/接口、现状缺口）字符串数组
open_questions：仍需 Owner 拍板、原型只能占位的口径项（如身份最终命名、必填字段、信息过期时长、联系方式脱敏策略）字符串数组。
'@

$fields = '{"task_id":"GULI-BRIDGE-002","supply":{"label":"","home_default":"","entries":[{"icon":"","label":"","route":"","table":""}],"feed_tabs":[{"key":"","label":""}],"publish_types":[{"key":"","name":"","desc":"","table":"","fields":[]}],"mine":[],"cards":[{"kind":"","title":"","region":"","meta":"","contact":""}],"notes":[]},"demand":{"label":"","home_default":"","entries":[],"feed_tabs":[],"publish_types":[],"mine":[],"cards":[],"notes":[]},"open_questions":[]}'

python scripts\taskctl.py dispatch --task GULI-BRIDGE-002 --bot session-dc40a8a2-f41f-4049-aa92-2c9b5d1d894a --wait 25 --polls 8 --requirements $req --fields $fields
