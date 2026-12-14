# BASELINE — 上游组件基线

- 责任人：qingchun
- 记录时间：2026-11-25
- 用途：锁定"我们依赖的是什么"，任何变更都要先比对这里。

---

## 一、纪律

1. 本文件只登记**依赖**，不登记自有代码（自有代码以 Git 为准）。
2. 任何升级/重装/改配置，先在本文件追加"变更记录"，再动手。
3. **0.5.1 已由 Owner 定性为二开版本，不作为基线、不作为评估对象**（2026-11-25）。仅留档，不参与选型与验证。
4. 哈希用 SHA-256 大写，路径写绝对路径。

---

## 二、DSH（Harness）

| 项 | 值 |
|---|---|
| 安装路径 | `D:\Program Files\DeepSeek Harness` |
| 产品版本 | `0.2.2-rc.5`（FileVersion `0.2.2.0`） |
| 配置档 | `C:\Users\Administrator\.dsh\profiles\desktop` |
| 运行进程 | `DeepSeek Harness.exe`，启动于 2026-11-24 22:28:58，PID 17132 |
| 已装插件 | `@yuyu/market` 0.1.7、`ds-bot` 0.3.10、`dsh-minimax-api` 0.2.2、`geo-website-plugin` @6c04bbc、`td-geo-workbench-plugin` @decb4f4 |
| 默认模型 | `deepseek-flash`（reasoningEffort high） |

**处置：禁改。** 升级/重装需 Owner 批准并留维护窗口。

---

## 三、ds-bot 0.3.10（运行基线）

| 文件 | 字节 | SHA-256 |
|---|---|---|
| `...\node_modules\ds-bot\index.js` | 5,814 | `3081D711A08AB523AC55874927AF21418ED4044736E8491BCE5BF25BD25DBB0F` |
| `...\src\host\mcp-server.js` | 22,127 | `E00095EEAC6192869B35D6F1AB14545DE983BC9E34EFFC37969A8384ED84F392` |
| `...\src\host\local-agents\mcp.js` | 6,187 | `B353366FCCF8D205D68D3DE653D174275EC547330F855FD6240F279B277B1D45` |
| `...\LICENSE` | 11,357 | （Apache-2.0，保留） |

安装路径：`C:\Users\Administrator\.dsh\profiles\desktop\node_modules\ds-bot`

**关键事实**：0.3.10 是**目前唯一带入站 MCP Server（`127.0.0.1:8797/mcp`）**的版本，工具集为 `list_bots / list_groups / send_to_bot / send_to_group / wait_for_reply / read_chat / list_waiting`。

---

## 四、ds-bot 0.5.1（二开版本，仅留档）

| 项 | 值 |
|---|---|
| 包 | `E:\迅雷下载\ds-bot-0.5.1.tgz`（10,531,034 字节，2026-11-24 13:36） |
| 定性 | **二开版本，Owner 决定不考虑**（2026-11-25） |
| 特征 | 无 `src/host/mcp-server.js`、`index.js` 零 MCP 引用、新增 `collab.js` / `persona.js` |
| 处置 | 保持原样，不安装、不评估、不并入基线 |

**注意**：其入站 MCP 缺失恰好说明"工厂的 MCP 能力不能绑在 ds-bot 版本上"，这是自建 `Guli MCP Hub` 的直接依据。

---

## 五、DSH Bot 运行数据（只读）

| 文件 | 字节 | SHA-256 |
|---|---|---|
| `C:\Users\Administrator\.dsh\bot\mcp.json` | 402 | `15068FB4625E86B1167ED0228FF1903CBC8ABFE9187B1EFB292DF42273D6B17B` |
| `C:\Users\Administrator\.dsh\bot\state.json` | 81,672 | `D72F7AA3D7EFE2DA25DF4E603F1A4FE65C1EC8BD6A5F36FC3EAE88D1196E5172` |

**处置：只读。** 任何修改需备份 + Owner 批准。

---

## 六、参考仓库

| 仓库 | 路径 | 分支 / HEAD | 状态 |
|---|---|---|---|
| mateclaw | `D:\guli\projects\_refs\mateclaw` | `dev` / `a504ae168758246cdd4d479d8da372b9c45dd2a0`（2026-10-04） | 干净，remote `github.com/mateaix/mateclaw` |
| matecloud | — | — | **本机无副本，未审计** |

---

## 七、本机工具链

| 工具 | 版本 |
|---|---|
| Python | 3.13.18 |
| Git | 2.53.0.windows.2 |
| OS | Windows（用户 `guliai\administrator`） |

---

## 八、变更记录

| 日期 | 变更 | 审批 |
|---|---|---|
| 2026-11-25 | 建立基线；确认 0.5.1 为二开版、不纳入基线 | Owner（qingchun） |
