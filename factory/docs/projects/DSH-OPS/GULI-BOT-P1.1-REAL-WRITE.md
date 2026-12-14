# Guli Bot P1.1 真实写回记录

| 项 | 值 |
|---|---|
| 执行时间 | 2026-11-27 13:56:22（Asia/Shanghai；审计时间为 UTC 05:56:22.900Z） |
| 执行版本 | `0.3.10-guli.3`；`.4` 只改显示名和内联审批意见，writer 未变 |
| 执行方式 | 退出 DSH 桌面 → 启动独立 `guli-p10` Web（127.0.0.1:14999）→ 通过插件路由 `POST /api/guli-bot/actions` |
| Actor | `Owner` |
| 动作 | `approve` |
| 卡片 | `pi-LIBRETAIL-s1-t1` |
| 结果 | `reported → done` |
| Revision | `1064 → 1065` |
| 审计 ID | `aud-20261127T05562-50234ede` |

## 执行前

- 真实 `state.json`：SHA-256 `6d59e1eebd3d8870398108a0e2494166b540cf72bfa756a91afb6354224155bf`，revision 1064，100,123 bytes。
- `state.lock` 由 DSH 桌面 PID 48344 持有。
- 手工备份：`C:\Users\Administrator\.dsh\bot\state.json.pre-p11-real-20261127-135616.json`，SHA-256 同上，并写 `.sha256`。
- 桌面退出：先调用窗口关闭，进程未完全退出；随后用 `taskkill /PID 37028 /T /F` 结束 DSH 桌面进程树。锁文件保留，但 PID 48344 已不存在，由 writer 按“死锁清理”流程处理。

## 写入结果

- 真实 state：SHA-256 `ea45d6749106fb6fff65e43ab8b33b1fa1956cc9176aca06c4a269b77790e4fe`，revision 1065，100,313 bytes，mtime `2026-11-27T13:56:22.9093518+08:00`。
- 插件备份：`C:\Users\Administrator\.dsh\bot\state.json.guli-backup-2026-11-27T05-56-22-900Z-aud-20261127T05562-50234ede.json`，100,123 bytes，SHA-256 等于写入前 `6d59...55bf`，`.sha256` 一致。
- 审计：`C:\Users\Administrator\.dsh\bot\guli-audit.jsonl`，当前 1 行；9 个必备字段齐全。
- 页面快照：revision 1065，审批卡从 3 张变为 2 张，剩余 `pi-LIBRETAIL-s1-t2`、`pi-LIBRETAIL-s1-t3`。
- `t1`：`status=done`，`review.state=approved`，`review.actor=Owner`，`review.reason=P1.1 真实写回：Owner 通过 t1（2026-11-27）`。
- 写回后 `state.lock` 已释放；独立 Web 已停止，14999 端口无监听；DSH 桌面未重新启动。

## 路由响应

```json
{
  "ok": true,
  "duplicate": false,
  "auditId": "aud-20261127T05562-50234ede",
  "itemId": "pi-LIBRETAIL-s1-t1",
  "action": "approve",
  "from": "reported",
  "to": "done",
  "revision": 1065,
  "revisionBefore": 1064,
  "revisionAfter": 1065,
  "stateSha256": "ea45d6749106fb6fff65e43ab8b33b1fa1956cc9176aca06c4a269b77790e4fe",
  "backupPath": "C:\\Users\\Administrator\\.dsh\\bot\\state.json.guli-backup-2026-11-27T05-56-22-900Z-aud-20261127T05562-50234ede.json"
}
```

## 备注

- 本轮只写回 1 张卡；`t2`、`t3` 仍为 `reported`，没有批量处理。
- 真实写回前的副本验收见 `GULI-BOT-P1.1-ACCEPTANCE.md`。
- 回滚方式：先停所有 DSH 进程，再把 `state.json.pre-p11-real-20261127-135616.json` 复制回 `state.json`，并重新核对 SHA。不要直接覆盖 `state.lock`；确认无存活 DSH 进程后再写。
