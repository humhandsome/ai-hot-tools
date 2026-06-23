param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8000,
    [string]$HostAddress = "127.0.0.1"
)

$python = ".\.venv-v2\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python v2 environment was not found at .\.venv-v2\Scripts\python.exe."
}

$portInUse = $false
$tcpClient = [System.Net.Sockets.TcpClient]::new()
try {
    $connectTask = $tcpClient.ConnectAsync($HostAddress, $Port)
    $portInUse = $connectTask.Wait(300) -and $tcpClient.Connected
} catch {
    $portInUse = $false
} finally {
    $tcpClient.Dispose()
}

if ($portInUse) {
    $listener = Get-NetTCPConnection -LocalAddress $HostAddress -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1
    $process = if ($listener) {
        Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
    } else {
        $null
    }
    $processDescription = if ($process) {
        "$($process.ProcessName) (PID $($process.Id))"
    } elseif ($listener) {
        "PID $($listener.OwningProcess)"
    } else {
        "another process"
    }
    throw "Port $HostAddress`:$Port is already in use by $processDescription. The web app may already be running. Use '.\scripts\dev-web.ps1 -Port 8010' to start another instance."
}

& $python -m uvicorn hotspot_v2.web:app --reload --host $HostAddress --port $Port
exit $LASTEXITCODE
