# Guli 桌面前端入口（P1.1）

## 现状

- 桌面 `desktop` profile 已安装 `guli-bot@0.3.10-guli.9`，DSH 运行后宿主监听 `127.0.0.1:8539`。
- 桌面“鱼鱼 Bot”是 ds-bot 的自定义外壳，不渲染 DSH 插件的 `sidebar.panellist`，所以 Guli 的侧栏按钮不会出现。
- 为不覆盖 ds-bot 的 `client.js`，用本地面板代理把真实 Guli 面板独立打开。

## 启动

双击桌面快捷方式：`Guli Bot 待确认中心.lnk`。

它会：

1. 如果 8540 未监听，启动 `ops/guli-panel-server.cjs`。
2. 用 Edge/Chrome 的 app 窗口并最大化打开 `http://127.0.0.1:8540/`。

## 显示大小

默认把面板整体放大 `1.25` 倍：`GULI_PANEL_SCALE=1.25`，同时窗口最大化。这样 1920×1080 下三栏、按钮和审批意见都可见。需要更大时，可在 app 窗口里按 `Ctrl` + `+`，Edge 会按站点记住；或启动前设置 `GULI_PANEL_SCALE=1.35`。

## 组成

- `guli-panel-server.cjs`：本地代理，监听 `127.0.0.1:8540`，上游 `127.0.0.1:8539`。
- `start-guli-panel.ps1`：拉起点进程并打开 app 窗口。
- `render-guli-panel.cjs`：无头截图验证脚本。
- `guli-panel-server.log` / `.err.log`：代理日志。

## 认证

DSH Web 用 `client-connection/browser-session` 凭据签发 `dsh-auth-<hash>` Cookie。代理从：

`C:\Users\Administrator\.dsh\.credentials.yaml`

读取 `records["client-connection/browser-session"].payload.secret`，按 `browser-auth` 的 v1 格式生成 Cookie。Cookie 只用于本机 8539，不落盘、不对外发送。

## 边界

- 只监听回环地址，不开放外网。
- DSH 端口不是 8539 时，用环境变量 `GULI_UPSTREAM` 覆盖。
- 面板是单机单用户入口；不是多用户身份系统。
- 写回仍走 Guli 自己的权限、revision、备份和审计；本入口不绕过它们。
- 桌面内 Guli 与 8539 宿主同进程，真实 `t2/t3` 未做第二次写回。
