# PRD 审稿包与三遍分析

> 适用：`谷粒·GPT审稿`（`openai-codex`，只读）。本文件只定义包与提示词，不替代 `GPT-REVIEW-GUARD.md`。
>
> 铁律：GPT 只出候选发现，不签 PASS/REJECT；最终由不同模型交叉复核 + Owner 裁决。

## 1. 发送前脱敏清单

- [ ] 客户真名、联系人、手机号、地址、合同号、报价、成本、毛利已删除或替换为 `ORG-*` / `ROLE-*` 占位。
- [ ] API Key、token、Cookie、OAuth 凭据、数据库连接串已删除。
- [ ] 完整源码、生产日志、真实订单/库存/财务数据已删除。
- [ ] 只保留字段名、类型、枚举、状态机、验收断言；不保留真实值。
- [ ] `source_hash` 由包正文计算，发送后不得再改包。
- [ ] 发送前跑 `node scripts/gpt-preflight.mjs`，EXIT 0 才发。

## 2. 审稿包模板

```text
【审稿包】
review_id: <PRD_ID>-<PASS>
project_id: LIBRETAIL
source_hash: <sha256>
pass: demand | boundary | acceptance
purpose: 只做候选发现，不写 PRD，不改文件，不签 PASS/REJECT

【目标与非目标】
...
【用户与场景】
...
【范围与不做】
...
【约束与依赖】
...
【状态机与主链路】
...
【数据、字段与权限】
...
【失败、重试、回滚】
...
【验收草案】
...
```

只发一个包；不把多个项目拼在一条消息里。包外不补充“我觉得应该怎样”的暗示。

## 3. 三遍提示词

三遍必须各自单独会话，避免上一遍结论污染下一遍。每遍都使用第 4 节输出格式。

### 第一遍：需求审讯

```text
你是只读审稿员，不是作者，也不是签字人。
下面是一个已脱敏的 PRD 审稿包，只包含目标、用户、范围、非目标、约束、状态机、字段、权限、失败/回滚、验收草案。
请只审“需求是否成立”：
1. 目标是否可观察、可验收，而不是口号；
2. 用户/角色是否覆盖主链路，是否有缺失角色；
3. 范围与不做是否互斥，是否有“说了不做但流程又依赖”的项；
4. 约束是否与目标冲突，是否把待定项写成了已定事实。

只输出有原文依据的候选发现，不要写完整 PRD，不要改任何文件，不要假设包外事实。
每条必须带：finding_id、severity、sourceSection、evidence、question、acceptance。
没有原文依据的，不要输出；无法判断写“信息不足”，不要编。
本轮只审：需求审讯。
```

### 第二遍：边界与异常

```text
你是只读审稿员，不是作者，也不是签字人。
下面是同一份已脱敏 PRD 审稿包。请只审“边界与异常”：
1. 状态机是否有不可达状态、死循环、跳步；
2. 库存池/批次/订单类型是否可能串池；
3. 权限矩阵是否有越权路径，跨组织是否默认拒绝；
4. 失败、重试、幂等、回滚是否可执行，是否有静默改数；
5. 待定项是否被流程偷偷当成已定。

只输出有原文依据的候选发现；不要写完整 PRD，不要改文件，不要假设包外事实。
每条必须带：finding_id、severity、sourceSection、evidence、question、acceptance。
没有原文依据的，不要输出；无法判断写“信息不足”，不要编。
本轮只审：边界与异常。
```

### 第三遍：验收标准

```text
你是只读审稿员，不是作者，也不是签字人。
下面是同一份已脱敏 PRD 审稿包。请只审“验收标准”：
1. 每条验收是否可观察、可机器判，是否有明确通过/失败条件；
2. 验收是否覆盖目标里的每个成功标准；
3. 是否存在“页面存在/接口返回 200”就当成通过的弱验收；
4. 是否有数据泄露、跨组织、幂等、回滚的负向用例；
5. 验收需要的证据是否写清（SQL、日志、文件、sha256、对账结果）。

只输出有原文依据的候选发现；不要写完整 PRD，不要改文件，不要假设包外事实。
每条必须带：finding_id、severity、sourceSection、evidence、question、acceptance。
没有原文依据的，不要输出；无法判断写“信息不足”，不要编。
本轮只审：验收标准。
```

## 4. 输出 JSON schema

```json
{
  "review_id": "PRD-LIBRETAIL-PILOT-01-DEMAND",
  "project_id": "LIBRETAIL",
  "source_hash": "...",
  "model": "openai-codex/gpt-6.2-sol",
  "sent_at": "2026-11-27T04:10:00+08:00",
  "pass": "demand",
  "findings": [
    {
      "finding_id": "F-001",
      "severity": "blocker|major|minor",
      "sourceSection": "5.1 订单状态",
      "evidence": "原文具体句子或字段",
      "question": "需要作者回答的问题",
      "acceptance": "可观察、可机器判的验收建议"
    }
  ]
}
```

校验器：`scripts/validate-step07-prereview.mjs`。schema 不通过不入库。

## 5. 人工可读表

| ID | 严重度 | 原文小节 | 证据 | 待回答 | 建议验收 | 人工筛选 |
|---|---|---|---|---|---|---|
| F-001 | major |  |  |  |  | keep / drop / duplicate |

人工只做三件事：删无原文依据、去重、把不可执行改成可执行；不改模型原文，保留 `raw`。

## 6. 发送与落盘

1. `node scripts/build-prd-packet.mjs --prd=docs/projects/LIBRETAIL/PRD-PILOT-01.md --pass=demand --out=docs/projects/LIBRETAIL/packets/PRD-LIBRETAIL-PILOT-01-demand.md`
2. `node scripts/gpt-preflight.mjs`，EXIT 0 才发。
3. 在 DSH `谷粒·GPT审稿` 单独会话发送；每遍新会话。
4. 原始回复落 `PRD-REVIEW-<date>.raw.md`；结构化落 `PRD-REVIEW-<date>.json`。
5. 记录模型、时间、tokens、额度到 `gpt-usage.jsonl`；不记正文。
