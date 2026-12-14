param(
    [switch]$KeepInflight,
    [switch]$SkipSandboxAcl
)

$ErrorActionPreference = 'Stop'
$dshExe = 'D:\Program Files\DeepSeek Harness\DeepSeek Harness.exe'
$dshState = 'C:\Users\Administrator\.dsh\bot\inflight.json'
$backupRoot = 'D:\guli\backups\dsh-repair'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupDir = Join-Path $backupRoot $stamp
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null

function Wait-DshPort {
    param([int]$Port = 8797, [int]$Seconds = 40)
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if ((Test-NetConnection -ComputerName 127.0.0.1 -Port $Port -WarningAction SilentlyContinue).TcpTestSucceeded) {
            return $true
        }
        Start-Sleep -Seconds 2
    }
    return $false
}

if (-not $SkipSandboxAcl) {
    $aclDirs = @(
        'C:\Users\Administrator\.codex\.sandbox',
        'C:\Users\Administrator\.codex\.sandbox-bin',
        'C:\Users\Administrator\.codex\.sandbox-secrets'
    )
    foreach ($dir in $aclDirs) {
        if (Test-Path -LiteralPath $dir) {
            $name = Split-Path $dir -Leaf
            & icacls $dir /save (Join-Path $backupDir "$name.acl") /t | Out-Null
            & icacls $dir /grant:r 'GULIAI\Administrator:(OI)(CI)F' 'BUILTIN\Administrators:(OI)(CI)F' 'NT AUTHORITY\SYSTEM:(OI)(CI)F' | Out-Null
        }
    }
}

if (Test-Path -LiteralPath $dshState) {
    Copy-Item -LiteralPath $dshState -Destination (Join-Path $backupDir 'inflight.json.bak') -Force
}

Get-Process -Name 'DeepSeek Harness' -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 4

if (-not $KeepInflight -and (Test-Path -LiteralPath $dshState)) {
    '{"turns":{},"queued":{}}' | Set-Content -LiteralPath $dshState -Encoding UTF8NoBOM
}

Start-Process -FilePath $dshExe
if (-not (Wait-DshPort)) {
    throw "DSH 启动后 8797 未就绪；备份在 $backupDir"
}

Write-Output "DSH 已启动，8797 就绪。备份：$backupDir"
