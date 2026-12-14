# 谷粒 Bot

基于 ds-bot 二开的长期在线 Bot 团队，跑在 DeepSeek Harness（dsh）上：主 Bot、Bot 间消息、群聊，都在这一个插件里。

> 上游底座是 `ds-bot`（包 ID 不变，升级链沿用）。本包只做品牌与界面层的二开，不改上游实现。

## 功能索引

- **长驻 Bot**：每个 Bot 是一个 dsh 会话，有自己的名字、角色、指令和模型。
- **群聊**：管理员先答或全员按序发言，成员用 `@` 指定；同一句里被点到的成员并行开工。
- **工作目录**：Bot 和群可以指定工作文件夹，跨目录写入需要你批准；dsh 数据目录一律拒绝。
- **权限预设**：每个 Bot 自带只读 / 工作区 / 完全访问三档，只有你能改，Bot 不能自己提权。
- **侧边栏面板**：`谷粒面板`（控制面 `guli-control`）集中看项目登记、证据闸门、单卡写回与审计。

## 安装与升级

profile 的 `package.json` 依赖指向本包 tgz；升级只换 tgz 版本，包 ID `ds-bot` 不变，升级链照常可用。

## 数据

- 团队状态：`%USERPROFILE%\.dsh\bot\state.json`
- 注册表与审计：同目录下 `registry.json`、`guli-registry-audit.jsonl`

## 卸载

从 profile 依赖里移除 `ds-bot` 并重启；数据目录保留，需要时可手动删。

完整的上游文档（英文）在源码仓库 `docs/UPSTREAM-README.md`，不打进 npm 包。
