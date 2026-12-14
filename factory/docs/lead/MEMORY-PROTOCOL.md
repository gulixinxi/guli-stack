# 记忆协议：工厂怎么"记着以前的事"

> 状态：2026-12-02 建立。机制早就有了（`taskctl memory` 三层 + journal 审计），**缺的是每轮必读必写的纪律**。
> 纪律写在 `docs\lead\FACTORY-LEAD.md` 第 1 节（读）和第 7 节（写）。

---

## 一、记忆分四层，各管各的

| 层 | 存在哪 | 装什么 | 谁写 | 谁能改 |
|---|---|---|---|---|
| **会话记忆** | Agent 自己的会话 | 这一轮刚发生的事 | Agent | Agent |
| **项目记忆** | `docs\agents\memory\project\<项目>\` | 这个项目的口径、术语、禁区 | 主控 | 主控 + Owner |
| **团队记忆** | `docs\agents\memory\team\MEMORY.md` | 跨项目都成立的口径 | 主控 | 主控 + Owner |
| **岗位记忆** | `docs\agents\memory\bot\<岗位名>\` | 这个岗位自己的经验（哪类活容易错） | 主控 | 主控 |
| **Owner 决定** | `docs\decisions.md` / `docs\declined.md` | Owner 亲口定的、亲口拒的 | 主控（代记） | **只有 Owner 能改** |

**"会话记忆"靠中台的 `resume` 续接**（同一对象的后续轮次接着上一轮的会话），
"项目/团队/岗位记忆"靠 `taskctl memory` 落盘，"Owner 决定"靠两个 md 文件。
四层缺一不可：只有会话记忆，Agent 换了模型就失忆；只有文件记忆，Agent 不会去读。

---

## 二、读：开工前必读

主控每轮开工，先读这四样，缺一不可：

```powershell
python -B scripts\taskctl.py memory show --layer team
python -B scripts\taskctl.py memory show --layer project --project <项目编号>
Get-Content docs\decisions.md
Get-Content docs\declined.md
```

外加本轮 `answers`（Owner 刚回答的内容，可能含新口径）。

## 三、写：收尾前必写

```powershell
python -B scripts\taskctl.py memory add --layer project --project <项目编号> --topic <主题> \
  --text "<确认过的事实或口径>" --by "主脑" --reason "<来源>"
```

每条记忆都进 `docs\agents\memory\journal.jsonl`，带改前/改后的 SHA256 ——
**谁在什么时候把什么改成了什么，查得到**。这也是"记忆不能靠 AI 自由发挥"的技术兜底。

---

## 四、三条判据（都过了才写）

1. **是确认过的事实或口径**，不是推测。推测标「待核」单列，不进正文。
2. **下次会用得上。** 只对这一次的细节不写。
3. **有来源。** `--reason` 说清是哪件事、哪张卡片、哪个 Owner 答复带来的。

## 五、什么不进记忆

- 账号、密码、密钥、客户隐私（走本地加密目录，用完即删）
- 只对这一次有效的细节
- 没核实的猜测
- 整段对话的复制（记结论，不记流水）

## 六、怎么检查记忆是不是真的在用

```powershell
python -B scripts\taskctl.py memory list      # 三层各多少份
python -B scripts\taskctl.py memory journal --limit 20   # 最近谁写了什么
```

**判据**：跑一轮真实任务后，`memory list` 的数字应该增加，`journal` 里应该有本轮的记录，
而且下一轮开工时 `memory show` 能读出来 —— 三者缺一，说明纪律没落地。

## 七、和 `docs\knowledge\` 的分工

- `docs\knowledge\` —— **口径层**：甲方口径、术语、禁区，给执行器用（建单时写进 `--inputs`）。
- `docs\agents\memory\` —— **记忆层**：这个项目/这个团队/这个岗位走过什么、吃过什么亏，给主控用。

前者是"世界是什么样"，后者是"我们在这上面吃过什么亏"。不要互相替代。
