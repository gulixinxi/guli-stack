# Guli Bot P1.1 验收报告

| 项 | 值 |
|---|---|
| 版本 | `0.3.10-guli.9`（A1–A18 在 `.3`，A19–A20 在 `.4`，A21–A24 在 `.9`，A25 在桌面 profile） |
| 验收日期 | 2026-11-27 |
| 结论 | **通过，带范围说明** |
| 测试状态 | `D:\guli\projects\guli-bot\p11-e2e\state.json`（真实 state 副本） |
| 真实 state（副本验收时） | `C:\Users\Administrator\.dsh\bot\state.json`，sha256 `6d59e1eebd3d8870398108a0e2494166b540cf72bfa756a91afb6354224155bf`，revision 1064，副本验收阶段未被改写 |
| 真实 state（当前） | 同上，revision 1065，sha256 `ea45d6749106fb6fff65e43ab8b33b1fa1956cc9176aca06c4a269b77790e4fe`，size 100,313 |
| 真实写回 | 2026-11-27 13:56 已单独执行 1 张，见 `GULI-BOT-P1.1-REAL-WRITE.md`；当前 state revision 1065、sha256 `ea45d674...0e4fe` |
| 单包 | `D:\guli\projects\guli-bot\package\guli-bot-0.3.10-guli.9.tgz`，1,037,661 bytes，SHA-256 `CB125007B715922F502FA5FDEB2985219101975A6A9206C0E81A87F3529D8008` |
| 独立 profile | `C:\Users\Administrator\.dsh\profiles\guli-p10`，已安装 `guli.9` |
| 桌面 profile | `C:\Users\Administrator\.dsh\profiles\desktop`，已安装 `guli.9`；`dsh.profile.bundles` 含 `guli-bot`；桌面 DSH 运行中，8539 端口为宿主 |

## 结论

P1.1 的单卡写回链路已打通：注册表准入、Owner 通过/打回、Bot 提交自己的任务、revision 校验、幂等、`state.lock` 拒绝、备份、9 字段审计、审计失败回滚、移动端详情和操作按钮，都有实测结果。

本轮补做两项可见功能：问题卡回答入口（仅最终审批人）和页面内注册表登记/启用/暂停/归档。问题卡的权限校验、选项校验和页面卡片已通过；另在隔离 DSH 新建一个有真实会话的验证 Bot，注入测试问题后 `POST /api/guli-bot/answer` 返回 200，问题从 `state.questions` 删除。随后把桌面凭证复制到隔离测试目录，并给验证 Bot 配 `deepseek-account/deepseek-flash`，Bot 产生可见回复，回答闭环完整成立。历史问题的原 Bot 会话不在隔离 DSH 里，仍保留，不能直接复用旧副本。注册表四项动作已在真实 DSH Web 页面完成，控制台 0 报错。

桌面生产 profile 已单独验证：`guli.9` 装进 `desktop`，DSH 重启后 8539 宿主的 `GET /api/guli-bot/snapshot` 返回 200（8,042 bytes，revision 1065、sha `ea45…0e4fe`），`GET /api/guli-bot/ui` 返回 200（79,713 bytes）。桌面鱼鱼 Bot 的自定义外壳会盖住 DSH 默认侧栏，因此 Guli 的 `sidebar.panellist` 入口不显示；新增本地面板代理 `127.0.0.1:8540`，用 `client-connection/browser-session` 的本地持久密钥签发 8539 认证 Cookie，再由 Edge/Chrome 以 app 窗口打开。桌面快捷方式 `Guli Bot 待确认中心.lnk` 已创建，真实面板可见，控制台无 pageerror（仅 favicon 404）。

范围说明：

1. 本报告的 A1–A18 是副本验收；真实 `state.json` 在该阶段未被改写。随后按 Owner 指令执行了 1 张真实写回：`t1` 通过，revision 1064 → 1065，见 `GULI-BOT-P1.1-REAL-WRITE.md`。
2. 跨进程持锁时，写回按设计返回 `STATE_LOCKED` 423；真实写回时已退出桌面并由独立 `guli-p10` Web 执行。桌面内 Guli 与 8539 宿主同进程，本轮只验证了读路径与页面可达，没有在真实桌面执行第二次写回，避免改动真实 `t2/t3`。
3. Owner 限定是“本地单用户 profile + 服务端 actor 校验 + DSH connection 路由”，没有做多用户密码/密钥身份认证；P1.1 仍不是多租户权限系统。
4. 问题卡只映射“已登记项目群成员 Bot”发出的问题，未映射问题只进 warning，不生成卡片；本轮历史问题副本生成 1 张卡、4 个选项。
5. profile 回滚沿用 P1.0 的“移出 bundle + 移出 node_modules + 恢复 profile”演练，本轮没有重复做一次完整回滚。
6. `.4` 只改界面显示名和内联审批意见；内部 `actor` 仍是 `Owner`，审计和权限比较不变。
7. 注册表登记/启用/暂停/归档已搬进页面；每次动作有确认弹窗、备份、`.sha256` 和独立 `guli-registry-audit.jsonl` 审计。
8. 桌面鱼鱼 Bot 外壳不渲染 DSH 插件的 `sidebar.panellist` 入口；本轮用本地面板代理 + app 窗口作为可见入口，不改 ds-bot 的 `client.js`。该入口是单机单用户桥，不是 DSH 原生侧栏。

## A1–A24

| 编号 | 检查项 | 实测结果 | 结论 |
|---|---|---|---|
| A1 | 单包装载 | profile 为 `0.3.10-guli.9`；`client.js` 78,533 bytes；`questions.js`、`answer.js`、`registry-writer.js`、`writer.js`、`registry.js` 都在包内 | 通过 |
| A2 | 注册表 | `guli-projects.json` 两条 `active`：`GULI-SITE`、`LIBRETAIL`；registry sha256 `5d1125c50d0812dc30f88b209c13c9111fcc6ac30fb1a6a08c17cac1e34c6d15` | 通过 |
| A3 | 先登记、后启用 | 合成未登记群：3 张卡 + `PROJECT_NOT_REGISTERED` 警告；登记为 `pending`：仍 3 张；置 `active`：4 张 | 通过 |
| A4 | P1.1 首页 | 模式 `P1.1 · 单卡写回`；3 张卡；详情有「通过」「打回」各 1 个 | 通过 |
| A5 | Owner 通过 | `t1`：`reported → done`；revision `1064 → 1065`；卡片 3 → 2；审计 1 条 | 通过 |
| A6 | Owner 打回 | `t2`：`reported → pending`；revision `1065 → 1066`；reason 保留；卡片 2 → 1；审计 1 条 | 通过 |
| A7 | 非 Owner 审批 | 返回 `FORBIDDEN_ACTOR` 403，未写 state | 通过 |
| A8 | 打回无原因 | 返回 `REASON_REQUIRED` 400，未写 state | 通过 |
| A9 | Bot 提交自己的任务 | `t4` 所属 Bot 提交：`pending → reported`；revision `1064 → 1065`；卡片 3 → 4 | 通过 |
| A10 | Bot 提交别人的任务 | 返回 `FORBIDDEN_ACTOR` 403 | 通过 |
| A11 | revision 过期 | 返回 `REVISION_CONFLICT` 409，带当前 revision | 通过 |
| A12 | 幂等 | 同 key 重试返回 `duplicate=true`、同一 `auditId`；同 key 不同 item 返回 `IDEMPOTENCY_CONFLICT` 409 | 通过 |
| A13 | 状态锁 | 真实 state 被 PID 48344 持锁时返回 `STATE_LOCKED` 423，未写 | 通过 |
| A14 | 移动端 | 390×844：`scrollWidth=390`、`clientWidth=390`；详情打开；「通过」「打回」都在 | 通过 |
| A15 | 审计字段 | 9 个必备字段齐全：`actor/action/itemId/from/to/revision/reason/idempotencyKey/timestamp`；另有 auditId、前后 revision、前后 sha、backupPath | 通过 |
| A16 | 审计失败回滚 | 审计路径不可写：返回 `AUDIT_WRITE_FAILED`；revision 仍 1064；state sha 仍 `6d59...55bf`；未留下半写状态 | 通过 |
| A17 | 副本验收阶段真实 state 未动 | 当时 sha256 `6d59...55bf`，size 100,123，mtime `2026-11-27T06:19:47.3564619+08:00`，`state.lock` 仍由 PID 48344 持有 | 通过 |
| A18 | 页面错误 | 端到端页面无 console error、无 pageerror；无表单 submit | 通过 |
| A19 | 显示名 | 顶部、详情、选项、页脚都显示“最终审批人”；内部 `actor` 仍为 `Owner`，权限比较和审计不变 | 通过 |
| A20 | 内联审批意见 | 详情出现 `#decisionNote` 文本域；打回不填原因被前端拦截；填写后 `t2` `reported → pending`，revision `1065 → 1066`，审计 reason 正确；`dialogs=0`，无 console error | 通过 |
| A21 | 问题卡生成 | 历史 revision 988 副本生成 1 张问题卡、4 个选项、自定义输入与提交按钮；`actions.answer.allowed=true`，`actorLabel=最终审批人`，无审批闸门 | 通过 |
| A22 | 问题卡 Owner 校验 | Owner 正常回答通过；`actor=Bot` 返回 `FORBIDDEN_ACTOR` 403；空回答 `ANSWER_REQUIRED` 400；单选选多 `ANSWER_SINGLE_ONLY` 400；未知选项 `ANSWER_OPTION_UNKNOWN` 400 | 通过 |
| A23 | 注册表页面闭环 | 真实 DSH Web 登记 `E2E-PROJ-3`：`pending → active → paused → archived`；每次确认弹窗出现；列表状态依次正确；`errors=[]` | 通过 |
| A24 | 问题卡回答闭环 | 隔离 DSH 新建真实 Bot 会话 `session-27f13a72-09ad-4a2b-9db0-f3b2e18cdcc2`，加入 `LIBRETAIL` 群；注入 `q-answer-e2e-002` 后快照生成卡，`POST /api/guli-bot/answer` 返回 200，问题从 state 删除；复制桌面凭证并给该 Bot 配 `deepseek-account/deepseek-flash`，Bot 回复“已确认收到问题卡回答…真实通道验证通过”；state revision 1001，剩余 1 张历史问题卡 | 通过 |
| A25 | 桌面生产 profile 可见入口 | `desktop` 已装 `0.3.10-guli.9`，`bundles` 含 `guli-bot`；桌面 DSH 重启后 8539 的 `snapshot` 200（revision 1065、sha `ea45…0e4fe`）、`ui` 200（79,713 bytes）；本地代理 8540 返回 `ui` 200/79,713 bytes、`snapshot` 200/8,042 bytes；Edge app 窗口最大化，默认 `GULI_PANEL_SCALE=1.25`，面板显示 2 项目/2 待处理/14 缺证据，`pageerror=[]`，仅 favicon 404；桌面快捷方式已创建 | 通过，带入口桥与 1.25 倍显示说明 |

## 关键证据

- 通过后：`dsh-p11-after-approve.png`；打回后：`dsh-p11-after-reject.png`；移动端：`dsh-p11-detail-390.png`。
- 审计：`D:\guli\projects\guli-bot\p11-e2e\guli-audit.jsonl`，2 条；第一条 `approve`、第二条 `reject`。
- 备份：`state.json.guli-backup-2026-11-27T05-18-06-670Z-aud-20261127T05180-36ed1401.json` 等。
- 锁拒绝：真实 state 返回 `STATE_LOCKED`，holderPid 48344。
- 注册表 CLI：`register` 默认 `pending`，`activate` 后才 `active`；`list` 可核对。
- `.4` 内联意见：`dsh-guli4-inline.png`；打回后：`dsh-guli4-after-reject.png`；测试脚本 `p11-test/e2e-inline.cjs`。
- `.9` 问题卡：`guli5-live-question-1600.png`、`guli5-question-1600.png`；脚本 `p11-test/preview-question.cjs`，结果 `cards=1/options=4/errors=[]`。
- `.9` 注册表页面：`guli7-register-1600.png`、`guli7-registry-actions-1600.png`；登记 `E2E-PROJ-3` 并完成启用/暂停/归档。
- `.9` 回答闭环：隔离 DSH 新建 `E2E 回答验证二`（`session-27f13a72...`），加入 `LIBRETAIL` 群并注入 `q-answer-e2e-002`；`POST /api/guli-bot/answer` 返回 200，问题被删除；配 `deepseek-account/deepseek-flash` 后 Bot 回复“已确认收到问题卡回答…真实通道验证通过”，state revision 1001；证据 `p11-dshhome/answer-e2e-model-result.json`。
- 桌面入口：`build/guli-desktop-panel-readable-1920.png`（最大化 + 1.25 倍）；面板代理 `ops/guli-panel-server.cjs`、启动器 `ops/start-guli-panel.ps1`、截图脚本 `ops/render-guli-panel.cjs`；快捷方式 `C:\Users\Administrator\Desktop\Guli Bot 待确认中心.lnk`。
- 桌面模型分配（`state.json` 的 `bots`）：大鱼/谷粒·策划/谷粒·复审/谷粒·验收 → `deepseek-account/deepseek-flash`；谷粒·执行/产品/供应链/零售/架构 → `minimax-api/MiniMax-M3.1-Flash`；谷粒·GPT审稿 → `openai-codex/gpt-6.2-sol`。Guli 面板本身不调用模型。

## 已知范围

- 副本验收阶段未写真实 state；真实写回已单独执行 1 张（`t1`），真实 `t2/t3` 仍为 `reported`。
- 问题卡只支持项目群内 Bot 的提问；Bot 单聊问题、批量操作、阶段自动放行、联网升级不在本轮。
- 回答闭环已用“新建真实 Bot 会话 + 配模型”的测试问题验证并消费，Bot 有可见回复；历史备份里的问题仍因原 Bot 会话不存在而保留，不做跨环境伪造。
- 测试用凭证是桌面 `.credentials.yaml` 的本地副本，只放在隔离 `p11-dshhome`；原 161 字节文件已备份，不能把该副本当生产配置分发。
- P1.1 没有多用户身份认证；Owner 是本地单用户语义；界面显示为“最终审批人”，内部 actor 仍是 `Owner`。
- 桌面入口依赖 8539 宿主和 8540 代理；DSH 端口变化时需同步改 `ops/guli-panel-server.cjs` 的 `GULI_UPSTREAM`。代理只监听 `127.0.0.1`，不对外网开放。
