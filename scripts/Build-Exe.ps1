$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Create .venv using the README first.' }
$previousPath = $env:PATH
Push-Location -LiteralPath $root
try {
    # Prevent unrelated applications on PATH from shadowing Windows or Qt DLLs.
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    New-Item -ItemType Directory -Force -Path 'build\pyinstaller' | Out-Null
    $common = @('--noconfirm', '--clean', '--onedir', '--windowed', '--paths', $root,
        '--workpath', 'build\pyinstaller', '--specpath', 'build\pyinstaller', '--distpath', 'dist')
    & $python -m PyInstaller @common --name ChannelServer scripts/channel_server_entry.py
    if ($LASTEXITCODE -ne 0) { throw 'ChannelServer build failed.' }
    & $python -m PyInstaller @common --name RadioClient --collect-binaries _sounddevice_data scripts/radio_client_entry.py
    if ($LASTEXITCODE -ne 0) { throw 'RadioClient build failed.' }
}
finally {
    $env:PATH = $previousPath
    Pop-Location
}
