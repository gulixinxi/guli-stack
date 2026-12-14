# Bot 命名规范 v1.1（槽位化：2026-11-25）

目的：侧栏一眼知道"它干什么"，脚本里也能拼对名字（派单是拿名字查 Bot 的）；**换模型不改名**。

## 格式（两层）

```
身份（槽位，永不变）：谷粒·<岗位><两位序号>
属性（可换）：        model / executor / bot_id  →  记在 docs/agents/bots.json
```

- 品牌前缀统一 `谷粒·`
- 岗位：`执行` / `复审` / `开发` / `审查` / `协调` / `队长`
- 序号两位：01、02（同岗位多开就往后排）
- **模型不再进名字**。侧栏显示名若还带 `-MMX` / `-DS` 后缀，视为历史兼容，下次重启 DSH 时统一去掉
- 名字里不写项目、不写日期、不写"临时""测试"——项目归属靠分组，不靠名字

## 槽位注册表（`docs/agents/bots.json`）

```json
{"slot": "执行01", "name": "谷粒·执行01", "role": "exec",
 "executor": "minimax-api", "model": "MiniMax-M3.1-Flash",
 "bot_id": "session-…", "enabled": true}
```

操作（都在 `taskctl` 里，不用碰 DSH）：

```powershell
python scripts\taskctl.py slot list
python scripts\taskctl.py slot bind --slot 执行01 --model deepseek-flash --executor deepseek-api
python scripts\taskctl.py slot disable --slot 执行01      # 停用但保留 bot_id，不删不重建
python scripts\taskctl.py slot enable  --slot 执行01
```

`create` / `assign` 的 `--agent` 既认槽位号（`执行01`），也认全名（`谷粒·执行01-MMX`），入库统一写槽位名。

## 现有 Bot 对照

| 现名（DSH 侧栏） | 槽位名 | 模型 | 岗位 |
|---|---|---|---|
| 谷粒·执行01-MMX | `谷粒·执行01` | minimax-api/MiniMax-M3.1-Flash | 主力执行 |
| 谷粒·复审01-DS | `谷粒·复审01` | deepseek-api/deepseek-flash | 复审 + 兜底执行 |
| 试点审查 | `谷粒·审查01`（待改） | minimax-api/MiniMax-M3.1-Flash | 试点复审，历史名保留 |
| 试点开发 | `谷粒·开发01`（待改） | local-codex-cli/default | 试点执行，历史名保留 |
| 试点协调 | `谷粒·协调01`（待改） | local-codex-cli/default | 试点协调，历史名保留 |
| 谷粒·架构 | 槽位名 | local-codex-cli/default | Owner 自用工程执行 |

## 规矩

1. 新建 Bot 一律按格式取名，不叫"新Bot""测试2"。
2. **换模型只改 `bots.json` 的 model/executor**，不动名字、不动 `mcp.json`、不重启。
3. 名字与 `bot_id` 的对应只在 `bots.json` 一处维护；`mcp.json` 只认 `bot_id`。
4. 一个岗位开第二个：`谷粒·执行02`，不要叫"谷粒·执行012"。
5. 停用先 `slot disable`，别在 DSH 里删 Bot——删了 id 就换，所有脚本都要跟着改。

## 角色与图标（占位先用系统自带，不画图）

7 个角色对外叫法 + 现在用的系统图标（DSH 内置形状 `shape` + 配色 `color`，或 emoji）。
正式角色图（每角色 5 动作 + 头像）暂缓，等出图后按 `assets/roles/<role>/<role>-<action>.png` 替换，不阻塞流程。

| 角色 | 岗位 | 现在谁干 | 占位图标 |
|---|---|---|---|
| 粒长 | 总调度、拆单、验收 | 豆包（我） | 🧭 导航 |
| 架构小粒 | 代码结构、迁移、疑难 | 谷粒·架构（Codex） | `shape: coder` |
| 数析小粒 | 数据核对、汇总、算量 | 谷粒·执行01-MMX | `shape: whale` + cyan |
| 仓序小粒 | 台账、看板、证据归位 | 还没 Bot（taskctl 承担） | 🗂 文件夹 |
| 守望小粒 | 复审、监控、卡点巡检 | 谷粒·复审01-DS | `shape: star` + red |
| 拓客小粒 | 同城线索、渠道素材 | 还没 Bot | 🎯 靶心 |
| 造物小粒 | 文案、图文、话术 | 谷粒·执行01-MMX（兼） | 🎨 调色板 |

规矩：一个角色只能有一个"主 Bot"；兼两个角色必须在 POOL 表里写明，复审时按两个角色都查。
看板状态用 emoji：⏳待派 📤已派 👌已接 🔧在跑 🔍待审 ✅核验 🏁验收 ❌失败 🚧卡住 ⛔取消。
