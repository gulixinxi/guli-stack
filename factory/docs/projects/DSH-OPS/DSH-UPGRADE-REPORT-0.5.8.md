# DSH + ds-bot 0.5.8 升级记录与回归结论

日期：2026-11-26
范围：本机 DSH Desktop profile、`ds-bot` 二开版 0.5.8、`dsh-chatgpt-plan` 0.1.4

## 一、版本口径（先纠正）

- `ds-bot@0.5.8` 是**二开版**，不是源项目的最新版；源项目最新仍是 `0.3.10`。
- 本机安装的是二开版 0.5.8，安装源是本地 tarball，不是 npm 源。
- 以后文档里不得把 0.5.8 写成“源项目最新版”，只写“二开版 0.5.8”。

## 二、已执行动作

1. 全量备份 `~/.dsh` 到：
   `D:\guli\backups\dsh-before-dsbot-0.5.8-20261126-205715`，约 419.7 MB。
2. 从二开源码打包：
   `D:\guli\packages\ds-bot-0.5.8.tgz`，1,442,128 字节，npm shasum `43ed1a3ecc3ed1678d5e5c3a14ac11dce5305a3d`。
3. 关闭 5 个 `DeepSeek Harness` 进程，修改 profile：
   `C:\Users\Administrator\.dsh\profiles\desktop\package.json`
   把 `ds-bot` 从 `^0.3.10` 改为 `file:D:/guli/packages/ds-bot-0.5.8.tgz`。
   改前备份：
   `C:\Users\Administrator\.dsh\profiles\desktop\package.json.bak-before-dsbot-0.5.8-20261126-205851`。
4. 在 profile 执行 `pnpm install --no-frozen-lockfile`，输出 `+ ds-bot 0.5.8 - ds-bot 0.3.10`，退出码 0。
5. 重启 DSH。当前有 5 个 `DeepSeek Harness` 进程，主窗口标题为 `谷粒·产品 — DeepSeek Harness`。

## 三、已确认事实

- `pnpm list ds-bot --depth 0` 结果为 `ds-bot@0.5.8`。
- `node_modules/ds-bot/package.json` 的 `name` 为 `ds-bot`，`version` 为 `0.5.8`。
- 0.5.8 首次启动写入了 seed docs：
  `C:\Users\Administrator\.dsh\AGENTS.md`
  `C:\Users\Administrator\.dsh\VOCAB.md`
  `C:\Users\Administrator\.dsh\prompt-inject.md`
- `state.json` 仍为 version 1，63,202 字节；现有 1 个主脑 + 8 个公共岗位（共 9 个 Bot）与 2 条 open questions 仍在，未被升级清空。
- 2026-11-26 21:24 发消息测试后，产品的问题卡显示“已用消息回答”，`state.json` 中只剩供应链 1 条 open question；这是正常交互结果，不是升级导致的数据丢失。
- `dsh-chatgpt-plan@0.1.4` 仍在 profile 依赖内；`~/.dsh/.credentials.yaml` 中有 `codex-plan/connection` 记录（本轮只核对键名，未读取令牌）。该插件是预览版，README 明确桌面端真实账号推理尚未官方验证，不能把“有连接记录”当成“生产可用”。

## 四、启动日志中的异常信号

### 1. 旧 session 索引警告（低风险，需清理）

多条：

```text
indexing session-... failed: session "..." not found
```

来自 `ds-bot/src/host/chat-index.js`。这些 session 已被归档或删除，但旧分段还在索引队列里。表现是启动时刷警告，不影响新会话；后续应做一次旧分段清理或重建索引。

### 2. 模型选择注入警告（中风险，需 UI 回归）

多条：

```text
the model selection session-... runs on was not read: cannot get property "agents" without inject
```

来自 `ds-bot/src/host/models.js` 的 `recordedSelection` 路径。含义是：读取某个旧 session 的模型选择时，运行环境没有注入 `agents` 属性，读取失败。进程没有崩，但不能仅凭“进程还在”判定模型选择页正常。必须打开 DSH 设置 → 模型、Bot 详情页、群成员页逐项核对：

- 模型下拉是否为空；
- 已选模型是否显示为“未应用”；
- 发一条消息是否真的走对应 provider；
- 切换模型后是否立即生效。

### 3. ChatGPT 额度错误（重要）

日志中已出现一次：

```text
You’ve hit your usage limit. Upgrade to Pro ... try again at Nov 26th, 2026 10:34 AM.
code: LOCAL_AGENT_QUOTA
bot: 试点协调
```

这说明 `dsh-chatgpt-plan` 链路此前确实发起过请求，并撞到 ChatGPT 方案额度。它**不消耗 OpenAI API Key 额度**，但会消耗 ChatGPT 方案内的 Work/Codex 用量；额度是方案级，不是无限的。详见 OpenAI 官方说明：[Using your ChatGPT plan in other apps and sites](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites)。

## 五、当前结论

- **安装层面：成功。** 版本、依赖、进程、备份、state 数据都符合预期。
- **功能层面：Step 01 UI 回归通过。** 模型选择页、Bot 详情页、群成员页、发消息、切模型五项均已实测；没有出现模型空白、无法发送或切换后不生效。详见第七节。
- **模型选择注入警告：启动期出现，但未阻断 UI。** 19:54 启动时出现 5 条 `cannot get property "agents" without inject`；21:24、21:35 两次发消息并切换模型后没有新增同类警告，模型下拉与切换均正常。仍需在 Step 02 数据契约改造时顺手清理旧 session 的 recordedSelection 读取路径。
- **不建议现在再叠加插件市场包。** 先把 0.5.8 的模型选择、群、审批卡、记忆跑通，再考虑 `@yuyu/plugin-market`。
- **回滚路径可用。** 若 UI 出现模型空白/无法发消息，先恢复 `package.json.bak` 并重装 0.3.10；只有 `~/.dsh` 数据损坏时才整体恢复 419.7 MB 备份，避免覆盖升级后新产生的会话。

## 六、回滚命令（需要时执行）

```powershell
# 1. 关闭 DSH
Get-Process -Name 'DeepSeek Harness' -ErrorAction SilentlyContinue | Stop-Process -Force

# 2. 恢复改前 package.json
Copy-Item 'C:\Users\Administrator\.dsh\profiles\desktop\package.json.bak-before-dsbot-0.5.8-20261126-205851' `
  'C:\Users\Administrator\.dsh\profiles\desktop\package.json' -Force

# 3. 重装
Set-Location 'C:\Users\Administrator\.dsh\profiles\desktop'
pnpm install --no-frozen-lockfile

# 4. 重启 DSH
& 'D:\Program Files\DeepSeek Harness\DeepSeek Harness.exe'
```

只有确认 state 数据损坏时，才恢复 `~/.dsh` 全量备份；恢复前先把当前 `~/.dsh` 另存一份，避免丢掉升级后新产生的数据。

## 七、Step 01 UI 回归结果（2026-11-26 21:20–21:35）

回归对象：`ds-bot@0.5.8` 二开版，主窗口 PID `28564`、HWND `2360620`。

| 检查项 | 实测结果 | 判定 |
|---|---|---|
| 模型选择页 | 谷粒·产品详情页“模型”下拉正常展开，列出 DeepSeek、DeepSeek Account、MiniMax；当前项为 `MiniMax M3.1 Flash`，带勾选标记；思考强度 High 滑杆可见 | 通过 |
| Bot 详情页 | 角色“产品”、权限“工作区内修改”、GitHub 连接器开启、工作文件夹 `guli-factory`（`D:\guli\projects\guli-factory`）均正常显示 | 通过 |
| 群成员页 | “图书馆配·项目组”右侧成员区显示 6 位：大鱼（管理员/主脑）、产品、供应链、零售、架构、验收；群公告可见 | 通过 |
| 发消息（MiniMax） | 在谷粒·产品发送 `ping`，21:24 收到回复“在。主人，线路正常。……”；问题卡变为“已用消息回答” | 通过 |
| 发消息（DeepSeek） | 在谷粒·验收发送 `45555+ 9.7`（键盘注入串位，非预期文本），21:35 收到回复“主人，我先把数字按字面计算：45555 + 9.7 = 45564.7……” | 通过 |
| 切模型 | `MiniMax M3.1 Flash` → `MiniMax M3` → 切回 `MiniMax M3.1 Flash`；两次切换都即时刷新，切回后 `state.json` 中产品仍为 `minimax-api/MiniMax-M3.1-Flash` | 通过 |
| 全局模型/服务商页 | 通过模型下拉底部“模型和服务商...”打开设置弹窗；左侧“模型”页显示 3 个服务商：DeepSeek、DeepSeek Account、MiniMax，各 2 个模型；DeepSeek 显示“已设置 key” | 通过 |

补充证据与边界：

- 发消息测试覆盖两个 provider：谷粒·产品（`minimax-api`，回复正常）与谷粒·验收（`deepseek-account`，回复正常）。验收那条消息因键盘注入串位变成 `45555+ 9.7`，内容不是预设的 `deepseek ping`，但 Bot 能接收、能推理、能回复，链路已验证；为避免再产生无用对话，不重发“干净文本”。
- 未在“图书馆配·项目组”群内发消息，避免触发 6 个 Bot 的群轮次与额外用量；群成员页与群公告已确认。
- 19:54 启动时出现 5 条 `cannot get property "agents" without inject`；21:24、21:35 两次发消息、切模型后没有新增同类警告。模型选择页未出现空白或“未应用”，说明该警告暂未阻断 UI。
- 旧 session 的 `session "..." not found` 索引警告仍在启动时出现，属于历史分段清理问题，不影响本次回归。
- 结论：Step 01 五项检查全部通过，可以进入 Step 02（多项目/审批数据契约）。回滚仍按第六节执行，本轮不需要回滚。
- 现场窗口已恢复原矩形 `723,161–2342,1337`，并已取消临时置顶。
