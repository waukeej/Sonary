$ErrorActionPreference = 'Stop'
$site = $PSScriptRoot
$bot = Join-Path $site 'SonaryBot'
$script = Join-Path $bot 'script.py'
$legacy = Join-Path (Split-Path $site -Parent) 'SonaryBot\script.py'
$processes = Get-CimInstance Win32_Process -Filter "Name LIKE 'python%.exe'"
function Test-SonaryScript([string]$path) {
    $target = $path.Replace('/', '\')
    return [bool]($processes | Where-Object {
        $_.CommandLine -and $_.CommandLine.Replace('/', '\').Contains($target)
    })
}
if (Test-SonaryScript $legacy) {
    throw 'Stop the other polling instance before starting SonaryBot.'
}
if ((Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) -and !(Test-SonaryScript (Join-Path $site 'app.py'))) {
    throw 'Another application is using port 5000.'
}
if (!(Test-SonaryScript $script)) {
    Start-Process -FilePath "$bot\.venv\Scripts\python.exe" -WorkingDirectory $bot -ArgumentList ('"' + $script + '"') -WindowStyle Hidden
}
if (!(Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath "$site\.venv\Scripts\python.exe" -WorkingDirectory $site -ArgumentList ('"' + $site + '\app.py"') -WindowStyle Hidden
}
for ($i=0; $i -lt 20; $i++) {
    $ready = Get-Item "$bot\polling.ready" -ErrorAction SilentlyContinue
    if ($ready -and $ready.LastWriteTime -gt (Get-Date).AddSeconds(-35) -and
        (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue)) {
        Write-Output 'Sonary http://127.0.0.1:5000 and SonaryBot ready'
        return
    }
    Start-Sleep -Seconds 1
}
throw 'Check Flask and Telegram polling readiness.'
