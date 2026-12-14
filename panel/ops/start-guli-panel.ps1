$ErrorActionPreference = 'SilentlyContinue'
$root = 'D:\guli\projects\guli-bot\ops'
$port = 8540
$node = (Get-Command node).Source
$listening = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
if (-not $listening) {
  Start-Process -FilePath $node -ArgumentList (Join-Path $root 'guli-panel-server.cjs') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $root 'guli-panel-server.log') -RedirectStandardError (Join-Path $root 'guli-panel-server.err.log')
  for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 250
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) { break }
  }
}
$url = "http://127.0.0.1:$port/"
$edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$chrome = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
if (Test-Path -LiteralPath $edge) {
  Start-Process -FilePath $edge -ArgumentList "--app=$url", '--start-maximized'
} elseif (Test-Path -LiteralPath $chrome) {
  Start-Process -FilePath $chrome -ArgumentList "--app=$url", '--start-maximized'
} else {
  Start-Process $url
}
