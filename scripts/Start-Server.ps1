$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Create .venv using the README first.' }
Push-Location -LiteralPath $root
try {
    & $python -m radio_sim.server --gui @args
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
