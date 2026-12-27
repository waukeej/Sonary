param([switch]$Stop)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$parent = Split-Path $root -Parent
$bot = Join-Path $root 'SonaryBot'
$sitePython = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath "$bot\script.py")) {
    $bot = Join-Path $parent 'SonaryBot'
    $idePython = Join-Path $parent '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $idePython) { $sitePython = $idePython }
}
$runtime = Join-Path $root 'instance\run'
[void][IO.Directory]::CreateDirectory($runtime)
$apps = @(
    @{Name='site'; Script="$root\app.py"; Python=$sitePython},
    @{Name='bot'; Script="$bot\script.py"; Python="$bot\.venv\Scripts\python.exe"}
)
function Get-SonaryOwnedProcess($app, $record) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$record.pid)"
    if ($process -and $process.CreationDate.ToUniversalTime().Ticks.ToString() -eq $record.created -and
        $process.ExecutablePath -eq $app.Python -and $process.CommandLine.Contains($app.Script) -and
        $process.CommandLine.Contains($record.run)) { return $process }
}
function Stop-SonaryManaged($app) {
    $file = Join-Path $runtime ($app.Name + '.json')
    if (!(Test-Path -LiteralPath $file)) { return }
    $record = Get-Content -Raw -LiteralPath $file | ConvertFrom-Json
    if ($record.run -notmatch '^[a-f0-9]{32}$') { throw 'Invalid Sonary process record.' }
    $flag = Join-Path $runtime ($record.run + '.stop')
    if (Get-SonaryOwnedProcess $app $record) {
        [IO.File]::WriteAllText($flag, 'stop')
        Wait-Process -Id $record.pid -Timeout 20 -ErrorAction SilentlyContinue
        if (Get-SonaryOwnedProcess $app $record) { throw "Still stopping $($app.Name). Retry stop." }
    } elseif (Get-Process -Id $record.pid -ErrorAction SilentlyContinue) {
        throw 'Process identity changed. No signal sent.'
    }
    if (Test-Path -LiteralPath $flag) { Remove-Item -LiteralPath $flag }
    Remove-Item -LiteralPath $file
}
function Start-SonaryManaged($app) {
    $file = Join-Path $runtime ($app.Name + '.json')
    if (Test-Path -LiteralPath $file) {
        $record = Get-Content -LiteralPath $file -Raw | ConvertFrom-Json
        if (Get-SonaryOwnedProcess $app $record) { return }
        Stop-SonaryManaged $app
    }
    $run = [guid]::NewGuid().ToString('N')
    $flag = Join-Path $runtime ($run + '.stop')
    $arguments = '"' + $app.Script + '" --sonary-stop-file "' + $flag + '"'
    $launcher = Start-Process -FilePath $app.Python -ArgumentList $arguments -WindowStyle Hidden -WorkingDirectory (Split-Path $app.Script -Parent) -PassThru
    try {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($launcher.Id)"
        if (!$process) { throw "Could not start $($app.Name)" }
        $record = @{pid=$launcher.Id; created=$process.CreationDate.ToUniversalTime().Ticks.ToString(); run=$run}
        $record | ConvertTo-Json | Set-Content -LiteralPath $file -Encoding ASCII
        if (!(Get-SonaryOwnedProcess $app $record)) { throw 'Could not verify process ownership.' }
    } catch {
        [IO.File]::WriteAllText($flag, 'stop')
        throw
    }
    $script:started += $app
}
$lock = [IO.File]::Open("$runtime\launcher.lock",'OpenOrCreate','ReadWrite','None')
$started = @()
try {
    if ($Stop) {
        Stop-SonaryManaged $apps[1]
        Stop-SonaryManaged $apps[0]
        Write-Output 'Sonary managed processes stopped.'
        return
    }
    $pythonProcesses = Get-CimInstance Win32_Process -Filter "Name LIKE 'python%.exe'"
    foreach ($app in $apps) {
        if (!(Test-Path -LiteralPath $app.Python)) { throw "Missing $($app.Python)" }
        $file = Join-Path $runtime ($app.Name + '.json')
        if ((Test-Path -LiteralPath $file) -and (Get-SonaryOwnedProcess $app (Get-Content -LiteralPath $file -Raw | ConvertFrom-Json))) { continue }
        if ($pythonProcesses | Where-Object { $_.CommandLine -and $_.CommandLine.Replace('/','\').Contains($app.Script) }) {
            throw "$($app.Name) already running outside launcher."
        }
        if ($app.Name -eq 'site' -and (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue)) {
            throw 'Port 5000 is already in use.'
        }
        if ($app.Name -eq 'bot' -and ($pythonProcesses | Where-Object { $_.CommandLine -match '(?i)[\\/](TG auth bot|SonaryBot)[\\/]script\.py' })) {
            throw 'Another Telegram polling process is active.'
        }
    }
    Start-SonaryManaged $apps[0]
    $ready = $false
    for ($i=0; $i -lt 20; $i++) {
        try {
            $ready = [bool](Invoke-RestMethod 'http://127.0.0.1:5000/auth/csrf' -TimeoutSec 2).csrf_token
            if ($ready) { break }
        } catch { }
        Start-Sleep -Milliseconds 250
    }
    if (!$ready) { throw 'Flask failed to start.' }
    $since = (Get-Date)
    Start-SonaryManaged $apps[1]
    if ($started -notcontains $apps[1]) { $since = $since.AddSeconds(-35) }
    for ($i=0; $i -lt 40; $i++) {
        $marker = Get-Item -LiteralPath "$bot\polling.ready" -ErrorAction SilentlyContinue
        if ($marker -and $marker.LastWriteTime -gt $since) {
            Write-Output 'Sonary http://127.0.0.1:5000 and SonaryBot ready.'
            return
        }
        Start-Sleep -Milliseconds 500
    }
    throw 'Telegram polling did not become ready.'
} catch {
    [array]::Reverse($started)
    foreach ($app in $started) { Stop-SonaryManaged $app }
    throw
} finally {
    $lock.Dispose()
}
