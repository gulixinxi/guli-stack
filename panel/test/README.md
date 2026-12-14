# 测试范围与跑法

这个包是**控制面**（谷粒面板），同时保留上游 0.3.10 的全部运行时源码与用例。`plugin.js` 只挂 `src/guli/host.js`（面板的五条路由），上游运行时入口 `index.js` 只在被单独挂载时才生效，不进插件的加载链路。

## 依赖装配（先做一次）

上游用例从 DSH 运行时解析 `@deepseek-ai/*` 与 `jsdom`、`esbuild`，本包自己不带这些。装齐：

```
npm install                # devDependencies：esbuild / react / react-dom / qrcode / xmldom
npm run harness            # dev/harness 装上 DSH 0.2.2-rc.1 + jsdom + oxlint + testkit
```

`test/harness-resolve.mjs` 会按 `DSH_HARNESS` → `dev/harness` → 上层 `deepseek-harness/` checkout 的顺序解析，装好 `dev/harness` 即生效。

## 跑法

```
npm test               # 控制面 6 项（健康 + 界面文案/路由）
npm run test:upstream  # 全量 276 个用例文件（含上游运行时套件）
npm run test:browser   # 上游浏览器用例，串行
```

两套的节奏不一样：`npm test` 是 6 个文件的 control 面用例，并发 2、单项 300s；`npm run test:upstream` 走 `scripts/test-upstream.mjs`，一个文件一个 node 子进程、同时最多 2 个，单项上限 600s、单文件 700s（`--parallel`、`--filter`、`--case-timeout` 可调）。单个文件红了会自动单独再跑一次，行尾标 `RETRY→PASS`（机器毛刺）或 `RETRY→FAIL`（真失败），只有后者算失败。

## 2026-11-28 的修复记录

全量从 1003 项 / 232 失败 → 现在 276 个文件、3865 项、全部通过（23 项按环境跳过）。根因分五类：

| 类别 | 表现 | 处理 |
| --- | --- | --- |
| 依赖没装 | 189 条 `ERR_MODULE_NOT_FOUND`（esbuild、dsh-llm、cordis、dsh-tools 等） | `npm install` + `npm run harness`，由 `harness-resolve.mjs` 解析到 `dev/harness` |
| 一把梭的长进程耗尽内存 | 跑到后半程整片 `v8 out of memory`、子进程 `exit 134`，同一个文件单独跑就过 | `npm run test:upstream` 改为 `scripts/test-upstream.mjs`：一个文件一个子进程、并行 2，内存只占单文件量级；`im`/`group-work`/`memory`/`connectors-gateway*`/`delivery-dedup` 这些自带子进程或依赖真实时钟的排在最后逐个跑 |
| 单文件超时 | `im`、`group-work` 单个文件 5 分钟以上，300s 会被误杀 | 跑器里单个用例上限 600s，单文件上限 700s |
| 单包目录布局 | 用例按 monorepo 布局找 `../ds-bot/src/client`、`../../app/ui/src`、`../../link/`、`../../start.ps1` | 改为优先读本包 `src/client`，兄弟包/根脚本不存在时带原因 skip（`link-bundle`、`phone`、`start-script`、`host-primitives` 的 app 段） |
| 改名与品牌 | `hello.plugin.name`、诊断版本行、entry 断言、`cordis.patch.yml`、`client.js` 构建来源 | 断言改成读 `package.json` 的名字/版本（接受 `-guli.18` 后缀）；`client.js` 改由 `build-guli-client.mjs --check` 校验；`plugin.js` 改为瘦入口 + `apply` 内动态 import，host 加载失败只让 apply 失败 |
| 固定在 10ms 的“等一下” | `im.test.js` 的 `flush()` 只 `delay(10)`，发消息走队列和定时器，机器一忙卡片就还没发出，4 条用例偶发红 | `flush()` 改为“连续两拍没有新消息才算静默”，上限 3s；`until`/`settle` 这类轮询上限统一放到 15s |

顺带修掉三个产品级问题：

- `src/host/local-agents/engines.js`：自定义本地 Agent 的 `command` 只要含空格就被判非法，Windows 上 `C:\Program Files\nodejs\node.exe` 一定被拒；现在绝对路径允许空格，只有裸命令名仍禁止。
- `plugin.js`：从静态 re-export 改成 `apply` 内 `await import('./src/guli/host.js')`，host 依赖解析失败时插件仍可导入（上游 #1237 / #1314 的意图）。
- `src/host/connectors/gateway.js`：`import('undici')` 是首请求时才加载，冷盘上光模块加载就要 1 秒多，连接器的第一次调用平白慢一秒；现在 `createGateway` 时预热。
