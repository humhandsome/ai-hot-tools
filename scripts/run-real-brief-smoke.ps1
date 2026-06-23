param(
    [string]$ApiKey,
    [string]$SecretFile,
    [string]$EnvFile,
    [string]$EnvVarName = "DEEPSEEK_API_KEY",
    [string]$ModelId = "deepseek-chat"
)

if (-not $ApiKey -and -not $SecretFile -and -not $EnvFile) {
    throw "Provide either -ApiKey, -SecretFile, or -EnvFile."
}

$python = ".\.venv-v2\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python v2 environment was not found at .\.venv-v2\Scripts\python.exe."
}

$env:RUN_REAL_BRIEF_SMOKE = "1"
$env:DEEPSEEK_MODEL_ID = $ModelId

if ($ApiKey) {
    $env:DEEPSEEK_API_KEY = $ApiKey
    Remove-Item Env:DEEPSEEK_SECRET_FILE -ErrorAction SilentlyContinue
    Remove-Item Env:DEEPSEEK_SECRET_REFERENCE -ErrorAction SilentlyContinue
}
elseif ($EnvFile) {
    $resolvedEnvFile = Resolve-Path -LiteralPath $EnvFile
    $line = Get-Content -LiteralPath $resolvedEnvFile.Path | Where-Object { $_ -match ("^\s*" + [Regex]::Escape($EnvVarName) + "\s*=") } | Select-Object -First 1
    if ($null -eq $line) {
        throw "Variable '$EnvVarName' was not found in $($resolvedEnvFile.Path)."
    }
    $envValue = ($line -split '=', 2)[1].Trim()
    if ([string]::IsNullOrWhiteSpace($envValue)) {
        throw "Variable '$EnvVarName' in $($resolvedEnvFile.Path) is empty."
    }
    $secretPath = Join-Path $env:TEMP "codex-deepseek-from-env.key"
    Set-Content -LiteralPath $secretPath -Value $envValue -NoNewline
    $env:DEEPSEEK_SECRET_FILE = $secretPath
    Remove-Item Env:DEEPSEEK_API_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:DEEPSEEK_SECRET_REFERENCE -ErrorAction SilentlyContinue
}
else {
    $resolvedSecretFile = Resolve-Path -LiteralPath $SecretFile
    $env:DEEPSEEK_SECRET_FILE = $resolvedSecretFile.Path
    Remove-Item Env:DEEPSEEK_API_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:DEEPSEEK_SECRET_REFERENCE -ErrorAction SilentlyContinue
}

try {
    & $python -m unittest tests_v2.test_real_smoke -v
    exit $LASTEXITCODE
}
finally {
    if ($EnvFile -and $env:DEEPSEEK_SECRET_FILE -and (Test-Path $env:DEEPSEEK_SECRET_FILE)) {
        Remove-Item -LiteralPath $env:DEEPSEEK_SECRET_FILE -ErrorAction SilentlyContinue
    }
}
