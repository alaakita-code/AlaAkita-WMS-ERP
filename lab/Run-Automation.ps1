$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 -X utf8 (Join-Path $Root 'verify.py')
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python -X utf8 (Join-Path $Root 'verify.py')
} else {
    Write-Host 'HOLD: Python 3.10+ not found. No installation attempted.'
    exit 2
}
exit $LASTEXITCODE
