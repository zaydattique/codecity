$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw 'Install 64-bit Python 3.12 before offline setup.' }
Get-Content SHA256SUMS.txt | ForEach-Object {
    if ($_ -match '^([a-f0-9]{64})  (.+)$') {
        $expected = $Matches[1]
        $relative = $Matches[2]
        $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $relative).Hash.ToLowerInvariant()
        if ($actual -ne $expected) { throw "Checksum mismatch: $relative" }
    }
}
py -3.12 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 venv failed.' }
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $python -m pip install --force-reinstall --no-index --find-links wheelhouse gullyshift==0.8.0
if ($LASTEXITCODE -ne 0) { throw 'Offline installation failed.' }
& $python -m gullyshift
