$python = ".\.venv-v2\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python v2 environment was not found at .\.venv-v2\Scripts\python.exe."
}

& $python -m hotspot_v2.scheduler
exit $LASTEXITCODE
