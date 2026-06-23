param(
    [switch]$IncludeRealSmoke,
    [string]$EnvFile = ".env",
    [string]$EnvVarName = "api_key",
    [string]$ModelId = "deepseek-v4-flash"
)

$python = ".\.venv-v2\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python v2 environment was not found at .\.venv-v2\Scripts\python.exe."
}

& $python -m unittest discover -s tests_v2 -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& "$PSScriptRoot\npm-v2.ps1" --prefix frontend test
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& "$PSScriptRoot\npm-v2.ps1" --prefix frontend run build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($IncludeRealSmoke) {
    & "$PSScriptRoot\run-real-brief-smoke.ps1" -EnvFile $EnvFile -EnvVarName $EnvVarName -ModelId $ModelId
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

exit 0
