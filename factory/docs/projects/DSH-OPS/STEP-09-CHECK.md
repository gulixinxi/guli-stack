# Step 09 验收记录：额度观测与 Kill Switch

> 状态：**ACTIVE_MONITORING（2026-11-27 03:50）**。机器验收 `STEP09_ACCEPTED`，25 项检查、0 失败。
>
> 定位：Step 09 是“发送前硬门 + 人工停用”的观测层，不是 ChatGPT 平台级应用限额。平台没有按应用设 10% 的原生入口，10% 仍按手工预算执行。

## 1. 验收条件

| 条件 | 结果 | 证据 |
|---|---|---|
| 用量报告可读调用数与失败率 | 3 calls / 3 ok / 0 failed / 0% | `gpt-usage-report-20261127.json` |
| 真实开关不会误拦 | `ARMED`、`block_new_requests=false`、preflight EXIT 0 | `gpt-kill-switch.json` + 命令输出 |
| 周剩余 89% 模拟触发 | `TRIPPED`、`WEEKLY_BUDGET_10_PCT_REACHED`、preflight EXIT 1 | `gpt-kill-switch.sim-89.json` |
| 连续 2 次失败模拟触发 | `TRIPPED`、`CONSECUTIVE_FAILURES_2` | `gpt-kill-switch.sim-2fail.json` |
| 不删除 Bot / 凭据 / 其他 Bot | `state.json` SHA256 前后一致；Bot 仍存在且 `read-only` | `STEP-09-ACCEPTANCE.json` |
| 可恢复 | 恢复条件写进 Guard：额度重置 + Owner 确认 + 空跑 | `GPT-REVIEW-GUARD.md` 第 7 节 |

## 2. 用量报告

2026-11-27 03:28 生成，统计全部 3 条真实记录：

- 调用数：3；成功 3；失败 0；失败率 0%。
- 输入 tokens：113,566（其中 uncached 6,302、cache read 107,264）。
- 输出 tokens：633；平均每次 211。
- 三个用途各 1 次：`empty-run`、`read-only-probe`、`synthetic-pre-review`。
- 来源哈希：`gpt-usage.jsonl` = `6377AAAD…572D7`；`gpt-quota-snapshot.json` = `51D33338…A91A3`。

报告文件：`gpt-usage-report-20261127.json`，1,684 bytes，SHA256 `BE5AA2C722BADE2FECEE0CB50B5A4837362544DE0EEB525E8A6EA78F7FFA0F78`。

## 3. Kill Switch 实测

- 真实口径：周剩余 100% > 90% 停止线，`status=ARMED`、`tripped=false`、`reason=NONE`；`gpt-preflight.mjs` 返回 `GPT_PREFLIGHT_OK`、EXIT 0。
- 模拟周剩余 89%：`status=TRIPPED`、`reason=WEEKLY_BUDGET_10_PCT_REACHED`、`block_new_requests=true`；preflight 返回 `GPT_PREFLIGHT_BLOCKED`、EXIT 1。
- 模拟连续 2 次失败：`status=TRIPPED`、`reason=CONSECUTIVE_FAILURES_2`、`block_new_requests=true`。
- 三层防线：`gpt-kill-switch.mjs` 判定 → `gpt-usage-report.mjs` 观测 → `gpt-preflight.mjs` 发送前拒绝新请求。
- 真实 UI 停用 `谷粒·GPT审稿` 是人工动作；脚本只写本地开关，不修改 `state.json`、不删 Bot、不碰凭据。

## 4. 文件与哈希

| 文件 | Bytes | SHA256 |
|---|---:|---|
| `gpt-usage-report.mjs` | 5,020 | `F07FD035123FBD0A27D212D576555EC5FCB8F30E29C944A5730ABBE2D02072E1` |
| `gpt-kill-switch.mjs` | 3,981 | `5E686C506C9821B6EB2BF5F81294893C64E8935A28DA6C8ABA70036FA3CC8ECC` |
| `gpt-preflight.mjs` | 1,145 | `5FB439A2BEB0C553F59A78F3EFA0276D66F85E3E6BBA2456611235F6B396F5E2` |
| `check-step09-acceptance.mjs` | 5,012 | `7CF4B794010BFA54FAB9FAB871FFD6FFAA7ECF39D80AAE63926B063711A044EA` |
| `gpt-kill-switch.json` | 871 | `8F7C15B853B215B4498856F5B505D901323FDB989E31AECE842DE3A5E277E0C5` |
| `gpt-kill-switch.sim-89.json` | 908 | `2A5A3F71D8E390CDE3393A152EA915B088A9FAFED3DED099BBC00415571BED6F` |
| `gpt-kill-switch.sim-2fail.json` | 903 | `214F1185692B490BF2B377CD469E2C5BEB5186F6C1804F35C1023F07EBC51202` |
| `STEP-09-ACCEPTANCE.json` | 3,997 | `1DF1D9073C88F17E74C0C108B15B42B78B04ED9DFF5E642DF56C123FC60FED66` |

## 5. 机器验收

命令：`node scripts/check-step09-acceptance.mjs`

输出：`status=STEP09_ACCEPTED`、`checks_total=25`、`checks_passed=25`、`failed=[]`、EXIT 0。

覆盖：报告字段与来源哈希、真实开关 ARMED、89% 与连续失败模拟、preflight 允许/阻断、`state.json` 哈希不变、Bot 名称/权限不变、Step 09 四个输出无凭据字符串。

## 6. 剩余边界

1. 真实 429 / `LOCAL_AGENT_QUOTA` 未故意触发；只做了规则级与模拟验收。
2. 平台没有按应用设 10% 周限额的原生入口；10% 是手工预算，不是平台强制。
3. UI 停用 Bot 未自动化；本地硬门已能拒绝新请求，实际停用仍需人工在 DSH UI 操作。
4. 真实 Step 07 三遍审稿仍未开始，卡在“选定试点项目 + 可脱敏 PRD”。

## 7. 回滚

- 停用脚本即可；删除 `gpt-kill-switch.json` 会让 preflight 返回 `GPT_PREFLIGHT_NO_SWITCH`、EXIT 2，属于 fail-closed。
- 不改 `state.json`、不删 Bot、不删凭据；`gpt-usage.jsonl` 与报告保留作审计。
- 恢复前按 Guard：额度重置 + Owner 确认 + 一次最小空跑，再重跑 `gpt-kill-switch.mjs` 确认 `ARMED`。
