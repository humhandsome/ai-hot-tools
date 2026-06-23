param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$NpmArgs
)

$nodePath = (Get-Command node -ErrorAction Stop).Source
$npmCli = Join-Path (Split-Path $nodePath) "node_modules\npm\bin\npm-cli.js"

if (-not (Test-Path $npmCli)) {
    throw "npm-cli.js was not found next to node.exe."
}

$env:npm_config_cache = Join-Path (Split-Path $PSScriptRoot) ".npm-cache"
& $nodePath $npmCli @NpmArgs
exit $LASTEXITCODE
