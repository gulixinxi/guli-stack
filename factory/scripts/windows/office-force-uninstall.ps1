# office-force-uninstall.ps1
# Purpose: force-remove an MSI-based Microsoft Office edition whose install source
#          (MSOCache / C:\Windows\Installer\*.msi) has been deleted, so normal
#          uninstall/repair aborts with "cannot find ProPlusWW.msi".
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\office-force-uninstall.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\office-force-uninstall.ps1 -Execute
# Default is DRY RUN (read-only). -Execute performs backup + deletion.
# MUST run elevated. If launched from a non-elevated shell, the script re-launches itself.
# Knowledge note: docs/knowledge/OFFICE-2010-UNINSTALL.md

param(
    [string]$YearLabel = '2010',      # 2010 / 2013 / 2016 ...
    [string]$OfficeDir = 'Office14',  # Office14 / Office15 / Office16
    [switch]$Execute
)

$ErrorActionPreference = 'SilentlyContinue'
$ts  = Get-Date -Format 'yyyyMMdd_HHmmss'
$log = Join-Path $env:TEMP "office-force-uninstall-$ts.log"
function L($m) { Write-Output $m; Add-Content -LiteralPath $log -Value $m -Encoding UTF8 }

# ---- elevation gate (dry run does not need elevation) ---------------------
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if ($Execute -and -not $isAdmin) {
    L 'NOT ELEVATED - relaunching with UAC prompt...'
    $argLine = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -YearLabel $YearLabel -OfficeDir $OfficeDir"
    if ($Execute) { $argLine += ' -Execute' }
    try {
        $p = Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Verb RunAs -ArgumentList $argLine -PassThru
        L ("relaunched pid=" + $p.Id + " ; log will be written by the child process")
        L ("child log dir: " + $env:TEMP)
    } catch {
        L ('relaunch failed: ' + $_.Exception.Message)
    }
    exit 2
}

L ("=== run " + (Get-Date) + "  year=$YearLabel  dir=$OfficeDir  Execute=" + $Execute.IsPresent + " ===")
L ("log: " + $log)

# ---- 1. diagnose ----------------------------------------------------------
$prodBase = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Installer\UserData\S-1-5-18\Products'
$products = @()
foreach ($k in (Get-ChildItem $prodBase)) {
    $ip = Get-ItemProperty (Join-Path $k.PSPath 'InstallProperties')
    if ($ip.DisplayName -and $ip.DisplayName -match 'Office' -and $ip.DisplayName -match $YearLabel `
        -and $ip.DisplayName -notmatch 'Visual Studio' -and $ip.DisplayName -notmatch 'Tools for Office') {
        $products += [PSCustomObject]@{ Packed = $k.PSChildName; Name = $ip.DisplayName; Path = $k.PSPath
                                        LocalPackage = $ip.LocalPackage; InstallSource = $ip.InstallSource }
    }
}
L "--- MSI products matched: $($products.Count)"
foreach ($p in $products) {
    L ("    " + $p.Packed + " | " + $p.Name)
    L ("        LocalPackage  = " + $p.LocalPackage + "  exists=" + (Test-Path $p.LocalPackage))
    L ("        InstallSource = " + $p.InstallSource + "  exists=" + (Test-Path $p.InstallSource))
}

$uninstallEntries = @()
foreach ($u in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',
                 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall')) {
    foreach ($s in (Get-ChildItem $u)) {
        $dn = (Get-ItemProperty $s.PSPath).DisplayName
        if ($dn -and $dn -match $YearLabel -and $dn -match 'Office' `
            -and $dn -notmatch 'Visual Studio' -and $dn -notmatch 'Tools for Office') {
            $uninstallEntries += [PSCustomObject]@{ Path = $s.PSPath; Name = $s.PSChildName; Display = $dn }
        }
    }
}
L "--- uninstall entries matched (includes hotfix/patch rows): $($uninstallEntries.Count)"

$pf    = $env:ProgramFiles
$pf86  = ${env:ProgramFiles(x86)}
$dirTargets = @(
    (Join-Path $pf   'Microsoft Office'),
    (Join-Path $pf86 'Microsoft Office'),
    (Join-Path $pf   "Common Files\Microsoft Shared\$OfficeDir"),
    (Join-Path $pf86 "Common Files\Microsoft Shared\$OfficeDir"),
    (Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\Microsoft Office"),
    'C:\MSOCache'
)
L '--- directory targets ---'
foreach ($d in $dirTargets) { L ("    $d exists=" + (Test-Path $d)) }

$regTargets = @(
    "HKLM:\SOFTWARE\Microsoft\Office\14.0",
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Office\14.0",
    "HKCU:\SOFTWARE\Microsoft\Office\14.0"
)
if ($YearLabel -ne '2010') { $regTargets = $regTargets | ForEach-Object { $_ -replace '14\.0', "$YearLabel.0" } }
L '--- registry targets ---'
foreach ($r in $regTargets) { L ("    $r exists=" + (Test-Path $r)) }

L '--- services ---'
foreach ($s in @('osppsvc','ose64')) { $x = Get-Service $s; L ("    $s " + $(if ($x) { 'present/' + $x.Status } else { 'absent' })) }

if (-not $Execute) { L '>>> DRY RUN ONLY. Nothing was changed. Re-run with -Execute to apply.'; L 'DONE'; exit 0 }

# ---- 2. backup ------------------------------------------------------------
$backup = Join-Path $env:TEMP ("office_uninstall_backup_" + $ts)
New-Item -ItemType Directory -Path $backup -Force | Out-Null
L ("--- backup -> " + $backup)
reg export 'HKLM\SOFTWARE\Microsoft\Office' (Join-Path $backup 'HKLM_Office.reg') /y | Out-Null
reg export 'HKCU\SOFTWARE\Microsoft\Office' (Join-Path $backup 'HKCU_Office.reg') /y | Out-Null
foreach ($p in $products) {
    reg export ("HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Installer\UserData\S-1-5-18\Products\" + $p.Packed) `
               (Join-Path $backup ("prod_" + $p.Packed + '.reg')) /y | Out-Null
}
Get-ChildItem $backup | ForEach-Object { L ("    " + $_.Name + " " + $_.Length + " bytes") }

# ---- 3. delete: services -> products -> patches -> registry ---------------
L '--- services ---'
sc.exe stop osppsvc   | Out-Null
sc.exe stop ose64     | Out-Null
sc.exe delete osppsvc | Out-Null
sc.exe delete ose64   | Out-Null

L '--- MSI product entries ---'
foreach ($p in $products) {
    Remove-Item -LiteralPath $p.Path -Recurse -Force
    L ("    " + $p.Packed + " removed, exists=" + (Test-Path $p.Path))
}

L '--- uninstall / hotfix entries ---'
foreach ($e in $uninstallEntries) {
    Remove-Item -LiteralPath $e.Path -Recurse -Force
    L ("    " + $e.Name + " removed, exists=" + (Test-Path $e.Path))
}

L '--- registry keys ---'
foreach ($r in $regTargets) {
    if (Test-Path $r) { Remove-Item -LiteralPath $r -Recurse -Force; L ("    $r removed, exists=" + (Test-Path $r)) }
}

# ---- 4. delete directories ------------------------------------------------
L '--- directories ---'
foreach ($d in $dirTargets) {
    if (Test-Path $d) {
        cmd /c "takeown /f `"$d`" /r /d y >nul 2>&1 & icacls `"$d`" /grant *S-1-5-32-544:F /t /q >nul 2>&1"
        Remove-Item -LiteralPath $d -Recurse -Force
        L ("    $d deleted, exists=" + (Test-Path $d))
    }
}

# ---- 5. verify ------------------------------------------------------------
L '--- VERIFY ---'
$left = 0
foreach ($k in (Get-ChildItem $prodBase)) {
    $ip = Get-ItemProperty (Join-Path $k.PSPath 'InstallProperties')
    if ($ip.DisplayName -match 'Office' -and $ip.DisplayName -match $YearLabel `
        -and $ip.DisplayName -notmatch 'Visual Studio' -and $ip.DisplayName -notmatch 'Tools for Office') {
        L ('    LEFT(product): ' + $ip.DisplayName); $left++
    }
}
foreach ($u in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall','HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall')) {
    foreach ($s in (Get-ChildItem $u)) {
        $dn = (Get-ItemProperty $s.PSPath).DisplayName
        if ($dn -and $dn -match 'Office' -and $dn -match $YearLabel -and $dn -notmatch 'Visual Studio' -and $dn -notmatch 'Tools for Office') {
            L ('    LEFT(uninstall): ' + $dn); $left++
        }
    }
}
L ("    remaining entries: " + $left)
L '    NOTE: "Visual Studio ... Tools for Office Runtime" must REMAIN - it is VSTO, not Office.'
L '    Reboot recommended so Programs and Features refreshes.'
L 'DONE'
