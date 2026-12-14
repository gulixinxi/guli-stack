# 记忆目录

三层记忆的落盘位置，由 `taskctl memory` 维护，**不要手改里面的文件**（手改会绕过 journal 审计）。

```
docs/agents/memory/
├── team/MEMORY.md                 跨项目都成立的口径
├── project/<项目编号>/MEMORY.md   这个项目的口径与术语
│   └── <主题>.md                 按主题分的细账（--topic 写进来的）
├── bot/<岗位名>/MEMORY.md         这个岗位自己的经验
└── journal.jsonl                  每次改动的审计（改前/改后 SHA256）
```

规矩、判据、怎么读怎么写：`docs\lead\MEMORY-PROTOCOL.md`。
主控手册：`docs\lead\FACTORY-LEAD.md`（第 1 节读、第 7 节写）。

常用命令：

```powershell
python -B scripts\taskctl.py memory list
python -B scripts\taskctl.py memory show --layer project --project <项目编号>
python -B scripts\taskctl.py memory add --layer project --project <项目编号> --topic <主题> --text "…" --by "主脑" --reason "…"
python -B scripts\taskctl.py memory journal --limit 20
```
