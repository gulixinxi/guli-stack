# 图书馆配 · 零售项目组

> 落到 DSH 的时间：2026-11-26。项目组 6 个 Bot，本轮只成队，不真正开发。

## 团队

| 岗位 | DSH Bot | session |
|---|---|---|
| 主脑 | 大鱼 | `session-ef28b2c7-3ba2-41ff-811c-af7d731cb354` |
| 产品 | 谷粒·产品 | `session-e545ba45-5ad8-4e7c-ab26-3f6d9be08b25` |
| 供应链 | 谷粒·供应链 | `session-104ee0f8-e8c4-467d-892e-1173f6e5a8db` |
| 零售 | 谷粒·零售 | `session-6d0e7a02-dc73-44e3-96fd-c1c61ebf6077` |
| 架构 | 谷粒·架构 | `session-274a431b-d318-4fb7-96f5-21cf5f2b658b` |
| 验收 | 谷粒·验收 | `session-96da9512-4c57-4d31-8312-0f5200d2f998` |

项目群：`图书馆配·项目组`，group id `session-668cef35-cde8-4d65-b64f-641ed8f3090b`，成员正好 6 个。

## 边界

- 5 个新岗位都落在 `公共岗位` 分组，工作目录 `D:\guli\projects\guli-factory`，effort `high`。
- 模型按“MiniMax 主力、DeepSeek 复审”分工：产品 / 供应链 / 零售 / 架构用 `minimax-api/MiniMax-M3.1-Flash`；验收用 `deepseek-account/deepseek-flash`，保证写审不同家族；主脑 `大鱼` 保持 DeepSeek 调度。
- 原有 `谷粒·策划 / 谷粒·执行 / 谷粒·复审` 保留为公共岗位，不属于这 6 人项目组。
- 角色说明在 `docs/agents/roles/`：`product-libretail.md`、`supply-libretail.md`、`retail-libretail.md`、`arch-libretail.md`、`qa-libretail.md`。
- 本轮只做岗位落位；未发开发任务，未改业务代码。

## 验收口径

库存不串、价格不串、MARC 可下发、单据可追溯、分账可对。
