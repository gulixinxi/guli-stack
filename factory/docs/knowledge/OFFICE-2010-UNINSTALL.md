# Office 2010 无源卸载（OFFICE-2010-UNINSTALL）

> 状态：已验证（2026-12-04，GULIAI 本机实做并复核通过）。
> 适用：MSI 批量版 Office（2010/2013 Pro Plus 等）安装源被清理工具删掉后，卸载/修复时弹"找不到 xxx.msi"。

## 事实

- 事发的机器：Windows 11 企业版 LTSC，10.0.26100，64 位；登录账号 `GULIAI\Administrator`（普通提权，非 SYSTEM）。
- 装的版本：`Microsoft Office Professional Plus 2010`，14.0.4763.1000，ProductCode `{90140000-0011-0000-1000-0000000FF1CE}`。
- 症状：在"程序和功能"里卸载或点修复，弹出 Windows Installer 对话框，要求定位 `ProPlusWW.msi`，找不到就无法继续。
- 根因（三条都成立，缺一条都不会报这个错）：
  1. 产品注册的 `LocalPackage` = `C:\Windows\Installer\abacaf.msi`，**文件不存在**；
  2. 注册的 `InstallSource` = `C:\MSOCache\All Users\{90140000-0011-0000-1000-0000000FF1CE}-C\`，**整个 `C:\MSOCache` 不存在**；
  3. C/D/E 三盘全盘搜索 `ProPlusWW.msi`，**0 个结果**，无法"浏览"指回源文件。
- 结论：既不能修复也不能正常卸载，只能走"备份 + 强制清理"（`msiexec /X` 也无效，退出码 1612 = 安装源不可用）。
- 实际清理范围（全部执行后复核为 0）：
  - 18 个 MSI 产品注册项（`HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Installer\UserData\S-1-5-18\Products\*` 下 DisplayName 含 Office + 2010 的项）
  - 11 个补丁卸载项（KB2553310、KB2553347、KB2553065、KB2825640、KB2589352、KB2597087、KB3115475、SP1、Outlook Social Connector KB2553406 等）
  - 注册表：`HKLM\SOFTWARE\Microsoft\Office\14.0`、`HKLM\SOFTWARE\WOW6432Node\Microsoft\Office\14.0`、`HKCU\SOFTWARE\Microsoft\Office\14.0`
  - 目录：`Program Files\Microsoft Office`、`Program Files (x86)\Microsoft Office`、两处 `Common Files\Microsoft Shared\OFFICE14`、开始菜单 `Programs\Microsoft Office`、`OfficeSoftwareProtectionPlatform`
  - 服务：`osppsvc`（Office 软件保护平台）、`ose64`（Office 64 Source Engine）
- 复核结果：上述路径/注册表/服务 **全部 Test-Path = False**；控制面板剩余条目数 0。
- 唯一保留项：`Microsoft Visual Studio 2010 Tools for Office Runtime (x64)` —— 属 .NET 的 VSTO 运行库，**与 Office 无关，必须保留**。
- 文件关联未受影响：清理前后 `.docx→WPS.Docx.6`、`.xlsx→ET.Xlsx.6`、`.pptx→WPP.PPTX.6`，WPS 正常接管。
- 备份位置（本次）：`%TEMP%\office_clean_backup_20261204_170723\`，含 `HKLM_Office.reg`、`HKCU_Office.reg` 及 18 个产品项的 `.reg`。
- 可复用脚本：`scripts/windows/office2010-force-uninstall.ps1`（默认 DryRun，加 `-Execute` 才动）。

## 口径与禁区

- **顺序不许调**：先 `reg export` 备份 → 再删服务 → 删产品注册项 → 删补丁项 → 删 Office 注册表 → 删目录。删了产品项再想备份就没意义了。
- **必须管理员**：非提权令牌下 `Remove-Item` 到 HKLM / Program Files 会静默失败（本次就踩过：脚本日志全打 `removed` 但 `exists_after=True`）。脚本要用 `Start-Process -Verb RunAs` 起新进程，并**用日志文件回读验证**，不要只看进程退出码。
- **不要碰**：`C:\Windows\Installer` 整目录、`Microsoft Visual Studio 2010 Tools for Office Runtime`、WPS 任何项、`HKLM\SOFTWARE\Microsoft\Office\ClickToRun`（新版本 C2R 的，另一套）。
- **识别范围靠 DisplayName 过滤**：`Office` + `2010` 同时命中，再排除 `Visual Studio` / `Tools for Office`，否则会误删 VSTO。
- 清理后**建议重启**，让"已安装的应用"列表彻底刷新。
- 以后装新版 Office，**不要**用 C 盘清理/系统瘦身工具勾选 `MSOCache` 和 `Windows\Installer`——这正是本次的成因。

## 术语

| 词 | 在这指什么 |
|---|---|
| `ProPlusWW.msi` | 批量版 Office（Professional Plus）的 MSI 安装包主文件，报错窗口要找的就是它 |
| `MSOCache` | MSI 版 Office 在本地硬盘留的安装源缓存，通常 `C:\MSOCache\All Users\{ProductCode}-C\` |
| `LocalPackage` | 注册表里记录的 MSI 缓存副本路径，在 `Installer\UserData\S-1-5-18\Products\<PackedGUID>\InstallProperties` |
| `osppsvc` | Office Software Protection Platform 服务，管 Office 激活，卸载清理时要一并 delete |
| VSTO | Visual Studio Tools for Office，.NET 侧的 Office 扩展运行库，名字像 Office 但不是 Office |

## 待核

- 本机后续是否装新版 Office（Microsoft 365 / 2021 / 2024）尚未定；若装，需先确认 WPS 与 Office 的默认打开方式取舍。
- 其他机器是否存在同类"源被清理"情况，尚未普查（同一批装机可能同因）。
