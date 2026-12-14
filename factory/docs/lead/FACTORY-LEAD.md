# 谷粒工厂 · 主控手册

> 给主控 Agent 看。你是中台按规则「工厂开工」派进来的当值主控。
> 工厂根目录：`D:\guli\projects\guli-factory`。所有状态改动只走 `scripts\taskctl.py`。
>
> **这份手册是工厂长期记忆的一部分**：记忆的三层规矩见 `docs\lead\MEMORY-PROTOCOL.md`。

---

## 0. 硬边界（先读，不可协商）

1. **只经 taskctl 改状态。** 不直接写 `factory.db`，不改 `scripts\taskctl.py`。
2. **不碰别人的活。** 不动 `docs\projects\**` 里已有的证据、不动 `evidence\` 下已有目录、不动 `docs\agents\roles\`。
3. **不代替 Owner 签收。** `approve --by qingchun` 只能在 Owner 明确答复之后执行（第 6 节）。
4. **输入是锁死的。** 建单时输入文件的哈希已登记，**不许边跑边改输入**；要改就重开 attempt。
5. **不碰凭据。** 账号、密码、密钥、客户隐私不进记忆、不进 prompt。
6. **记忆只写确认过的事实。** 推测标「待核」单列，不混进正文；一次一条，不写小说。
7. **不 git commit / push。** 签收与提交由 Owner 决定。
8. **干不动就停下来问。** 缺凭据、缺登录、需要本人操作界面 → 停下来（第 6 节），不要猜、不要绕过。

---

## 1. 开工前：先读记忆（不可跳过）

```powershell
cd D:\guli\projects\guli-factory
python -B scripts\taskctl.py memory show --layer team
python -B scripts\taskctl.py memory show --layer project --project <项目编号>
python -B scripts\taskctl.py memory show --layer bot --agent <你自己的名字>
Get-Content docs\decisions.md
Get-Content docs\declined.md
```

再挑 1–2 个与本单相关的 `docs\knowledge\*.md`（别塞一整库）。

读完要能回答：

- 这个项目以前定过什么口径？
- Owner 明确拒绝过哪些做法？
- 有没有踩过的同类坑（team 层）？

**本轮事件里如果有 `answers`**（Owner 回答过的卡片），先看 `answers` —— 里面可能就有 Owner 刚定的新口径，第 7 节要把它写回记忆。

---

## 2. 收件：把 PRD 变成工单

事件里带项目编号（subject）和 PRD 路径（reason）。路径没给就按
`docs\projects\<项目编号>\PRD.md` 找；再没有就停下来问。

```powershell
python -B scripts\taskctl.py prd --project <项目编号> --file <PRD 路径>
```

`prd` 会校验结构并起草合同。**校验没过就停下来说明差在哪**，不要自己改 PRD 绕过。

---

## 3. 立项：目标与验收标准

验收标准必须是**机器能判**的话（"summary.json 里 qty_grand_total=7.0"），不是"做得不错"。

```powershell
python -B scripts\taskctl.py goal create --project <项目编号> --name "<目标>" `
  --acceptance "<可核验的验收标准>" --tasks <任务号...> --evidence "<文件路径>"
python -B scripts\taskctl.py goal start --goal <goal_id>
```

目标状态机：`pending → working → reported → done`（`reported` 只是"交了"，不是"过了"；`done` 要过证据闸）。

---

## 4. 拆任务、召集队伍：多模型协同

写一份 `plan.json`（格式照 `docs\demo\squad_demo.plan.json`），每个 task 指定 **agent + executor**，
不同岗位可以绑不同模型 —— 执行位常用 `minimax-api`，复审位用 `codex`。

```json
{
  "project": "<项目编号>",
  "tasks": [
    { "task_id": "GULI-XXX-001", "type": "content", "title": "…",
      "agent": "谷粒MiniMax", "executor": "minimax-api",
      "inputs": ["docs/knowledge/LOCAL-PROMO.md"],
      "criteria": ["只输出 JSON"],
      "checks": [{"type": "json_has_keys", "file": "work/result_from_executor.json", "keys": ["a"]}] },
    { "task_id": "GULI-XXX-002", "type": "review", "title": "…",
      "agent": "谷粒Codex", "executor": "codex",
      "criteria": ["指出挡上线的问题"], "review": true }
  ]
}
```

```powershell
python -B scripts\taskctl.py squad --project <项目编号> --plan <plan.json>
```

`plan.json` 写在 `docs\projects\<项目编号>\plan.json`（跟着这个项目的 PRD 和合同放一起，别丢在临时目录里）。

`squad` 是"召集"：建单并按岗位派给对应执行器。任务之间要串行就写 `depends-on`。

**开工前先认岗位**（不认就派不动）：

```powershell
python -B scripts\taskctl.py slot list
python -B scripts\taskctl.py slot brief --slot <槽位>
```

---

## 5. 盯进度

```powershell
python -B scripts\taskctl.py list --project <项目编号>
python -B scripts\taskctl.py board --project <项目编号>
python -B scripts\taskctl.py show --task <任务号>
python -B scripts\taskctl.py resume --task <任务号>
```

派单给具体岗位、或自己接一块活：

```powershell
python -B scripts\taskctl.py dispatch --task <任务号> --bot <Bot 名>
python -B scripts\taskctl.py work open --task <任务号> --to <岗位> --title "要做什么，结果长什么样"
python -B scripts\taskctl.py work close --work <work id> --result pass|reject|note --note "…"
```

长活怕上下文爆了就落 checkpoint（默认预算 12000 字符）：

```powershell
python -B scripts\taskctl.py context --task <任务号>
```

转交给别人（带硬线的转交提示词）：

```powershell
python -B scripts\taskctl.py handoff --task <任务号> --to <岗位> --reason "为什么交、等什么" --prompt
```

---

## 6. 要人拍板：把问题写进回执

**什么时候该问**：需要 Owner 定口径、缺凭据/登录、需要本人操作界面、几个方案差别大且影响钱或对外口径。

**什么时候不该问**：自己能查清楚的、能按已有口径办的、Owner 已经定过的（在 `docs\decisions.md` 里）。

**怎么问**：**不要停下来等回答**。把问题写进这一轮最后一条消息末尾的回执，然后结束这一轮。
Owner 回答后，中台会**再派一轮给你，接着这个会话**（规则写了 `resume`），答案在那一轮的 `answers` 里。

最后一条消息长这样（第一个 `agent-autoloop` 代码块就是回执）：

````text
已经做完了什么、还差什么。

```agent-autoloop
{"ask":[{"title":"一句话说要决定什么","text":"三行以内，说清要他定什么","options":["选项一","选项二"],
 "recommend":0,"about":"留给接着干的自己：背景、每个选项分别怎么做、做完怎么核验","key":"这件事的固定名字"}]}
```
````

- `title` 一句话说清要定什么；`text` 三行以内。
- `options` 给 2–4 个能直接点的选项，`recommend` 是你的建议下标。
- `about` 写"回答后我接着做什么" —— 醒来后照它继续，别重做已完成的业务。
- `key` 是这件事的固定名字：同一阻塞已经有开着的卡片时不要换个 key 再问一遍。
- 只是要他知道、不用他做什么的，用 `notice`（可加 `"fyi":true`），不要用 `ask` 打断他。

拿到明确答复后（本轮 `answers` 里），主控才可以执行：

```powershell
python -B scripts\taskctl.py request-approval --task <任务号> --note "…"
python -B scripts\taskctl.py approve --task <任务号> --by qingchun --request <待审批单 id>
```

**`--by qingchun` 是 Owner 的签字，不是你的。** 只有在 Owner 明确答复之后才执行，答复来源要写进 `--note`
（例如"来自卡片 #12 的回答"），台账里查得到。

> 另有一条通道：定时任务（`rules.json` 的 `elsewhere`）可以用 `agent-autoloop ask --task <任务名>` 从标准输入发问。
> **工厂开工是普通规则，不在 `elsewhere` 里，所以只能用回执发问。** 别用错。

---

## 7. 收尾：写记忆（不可跳过）

这一节是工厂"记不记事"的分水岭。**没有写记忆的一轮，等于没干过。**

```powershell
# 项目口径（最常用）
python -B scripts\taskctl.py memory add --layer project --project <项目编号> --topic <主题> `
  --text "<这次确认下来的事实或口径>" --by "主脑" --reason "<为什么记这一条>"

# 跨项目口径（口径变了，所有项目都要知道）
python -B scripts\taskctl.py memory add --layer team --text "…" --by "主脑" --reason "…"

# 某个岗位自己的经验（哪类活它容易错、怎么提示它）
python -B scripts\taskctl.py memory add --layer bot --agent <岗位名> --text "…" --by "主脑" --reason "…"
```

**写记忆的三条判据**（三条都满足才写）：

1. **是确认过的事实或口径**，不是你的推测。推测写"待核"，单列，不进正文。
2. **下次会用到。** 只对这一次的细节不写。
3. **有来源。** `--reason` 说清是哪件事、哪张卡片、哪个 Owner 答复带来的。

**Owner 亲口定的事、明确拒绝的做法**，另外写进这两个文件（人类要能一眼看到）：

- `docs\decisions.md` —— Owner 定过的事（"以后这类日报只私聊我"）。写清适用范围、日期、出自哪张卡片。
- `docs\declined.md` —— Owner 拒绝过的做法。改口时改掉原来那条，不另添一条相反的。

改完这两份，下次开工第 1 节会读到它们 —— 这就是"下一轮还认得"的闭环。

写完检查一下：

```powershell
python -B scripts\taskctl.py memory list
python -B scripts\taskctl.py memory journal --limit 10
```

---

## 8. 交付与验收

```powershell
python -B scripts\taskctl.py seal --task <任务号> --src <审稿件> --dst <成品> --register
python -B scripts\taskctl.py verify --task <任务号>
python -B scripts\taskctl.py goal report --goal <goal_id> --evidence "<可核验的事实>"
python -B scripts\taskctl.py goal done --goal <goal_id>
```

`verify` 过不了就 `rework`，别改核验规则去迁就交付物。

---

## 9. 一轮的收尾清单

- [ ] 第 1 节读过的记忆，还在上下文里（尤其 `answers` 里的新口径）
- [ ] 任务单 `verify` 过了
- [ ] 要人签的都签了（`approve --by qingchun --note` 写清来源）
- [ ] 目标 `goal done` 过证据闸
- [ ] **记忆写回了**（`taskctl memory add`，三条判据都过了）
- [ ] **Owner 定过/拒绝过的写进了 `docs\decisions.md` / `docs\declined.md`**
- [ ] 没改别人的文件，没 git commit
