$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$previous = @{}
foreach ($name in @('PATH', 'PYTHONPATH', 'PYTHONHOME', 'LOCALAPPDATA', 'QT_QPA_PLATFORM')) {
    $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
$testData = Join-Path $env:TEMP ('radio-bundle-smoke-' + [Guid]::NewGuid())
New-Item -ItemType Directory -Path $testData | Out-Null
try {
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    $env:PYTHONPATH = $null
    $env:PYTHONHOME = $null
    $env:LOCALAPPDATA = $testData
    $env:QT_QPA_PLATFORM = 'offscreen'
    foreach ($name in @('ChannelServer', 'RadioClient')) {
        $file = Join-Path $root "dist\$name\$name.exe"
        $stderr = Join-Path $testData "$name-stderr.txt"
        $process = Start-Process -FilePath $file -WorkingDirectory $testData -WindowStyle Hidden -PassThru -RedirectStandardError $stderr
        try {
            $log = Join-Path $testData "VirtualWalkieTalkie\logs\$name-$($process.Id).log"
            $deadline = [DateTime]::UtcNow.AddSeconds(35)
            $ready = $false
            do {
                Start-Sleep -Milliseconds 250
                if (Test-Path -LiteralPath $log) {
                    $contents = Get-Content -Raw -LiteralPath $log
                    $ready = $contents -match 'dashboard ready'
                    if ($contents -match 'Unable to start|Unhandled application error') { throw $contents }
                }
                $process.Refresh()
            } until ($ready -or $process.HasExited -or [DateTime]::UtcNow -ge $deadline)
            if (-not $ready -or $process.HasExited) {
                $detail = Get-Content -Raw -LiteralPath $stderr
                throw "$name did not open. Log: $log `n$detail"
            }
            Write-Output "$name opened and wrote its application log."
        }
        finally {
            if (-not $process.HasExited) { Stop-Process -InputObject $process }
        }
    }
}
finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
}
