#!/usr/bin/env python3
"""Build the Step 08 cross-review prompt payload from Step 07 results."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\guli\projects\guli-factory")
LIB = ROOT / "docs" / "projects" / "LIBRETAIL"
REVIEW = LIB / "PRD-REVIEW-20261127.json"
PRD = LIB / "PRD-PILOT-01.md"
OUT = LIB / "STEP08-CROSS-REVIEW-PROMPT.md"

review = json.loads(REVIEW.read_text(encoding="utf-8"))
findings = review["findings"]
prd = PRD.read_text(encoding="utf-8")

compact = []
for f in findings:
    compact.append({
        "finding_id": f["finding_id"],
        "severity": f["severity"],
        "sourceSection": f["sourceSection"],
        "evidence": f["evidence"],
        "question": f["question"],
        "acceptance": f["acceptance"],
    })

prompt = f"""你是只读交叉复核员，不是作者，也不是签字人。
你不改 PRD、不改文件、不写代码、不查数据库、不调用工具、不签 PASS/REJECT。

# 输入 A：事实源 PRD（已脱敏，内部真实项目，不含客户现场数据）
```markdown
{prd}
```

# 输入 B：26 条候选发现（来自 openai-codex/gpt-6.2-sol 三遍审稿，未复核）
```json
{json.dumps(compact, ensure_ascii=False, indent=2)}
```

# 你的任务
逐条只判三件事：
1. 有无原文依据：`evidence` 是否能指回 `sourceSection` 的 PRD 原文；不能只靠模型推断。
2. 是否与事实源矛盾：是否与 PRD 条款、D1–D4 待确认状态或“内部试点、非客户现场”边界冲突。
3. 是否可执行/可验收：`acceptance` 是否可观察、可机器判，是否依赖未确认项或本期不做项。

# 判定口径
- `accept`：原文依据成立，且 acceptance 可执行；不要求作者已改 PRD，只表示“这条问题成立、建议验收可用”。
- `reject`：没有原文依据，或与 PRD 原文/事实边界直接矛盾，或重复到无法独立执行。
- `needs-owner`：需要 Owner 做产品/商务/合规选择；依赖 D1–D4 未确认项；或 acceptance 需要本期不做的能力才能执行。
- 不确定就 `needs-owner`，不要编依据。
- 不得因为“模型说通过”就给 accept；不得把模型原文当事实。

# 输出格式
只输出 JSONL，每行一个对象，不要 Markdown 表格、不要解释段、不要前言。
必须覆盖全部 26 个 `finding_id`，每个恰好一次。字段固定为：
{{"finding_id":"DEMAND-001","verdict":"accept|reject|needs-owner","reason":"不超过80字","evidence_anchor":"PRD 小节或原文短句","fact_conflict":"none 或具体冲突小节","executable":"pass|partial|fail"}}

# 额外约束
- `reason` 必须说明是三类判断中的哪一类，不复述模型原文。
- `evidence_anchor` 必须能对上 PRD 的 `§` 小节或 D1–D4；对不上就 reject 或 needs-owner。
- `executable` 只评 acceptance，不评代码实现难度。
- 不要输出 `PASS`、`REJECT` 作为整体结论；只输出逐条 verdict。
"""

OUT.write_text(prompt, encoding="utf-8")
print(json.dumps({"out": str(OUT), "chars": len(prompt), "findings": len(compact)}, ensure_ascii=False))
