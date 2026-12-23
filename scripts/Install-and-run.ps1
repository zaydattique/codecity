param([switch]$Diagnostic)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw 'Install 64-bit Python 3.12 before offline setup.' }
$root = [IO.Path]::GetFullPath($PSScriptRoot) + [IO.Path]::DirectorySeparatorChar
$seen = @{}
foreach ($line in Get-Content SHA256SUMS.txt) {
    if ($line -notmatch '^([a-f0-9]{64})  (.+)$') { throw 'Invalid checksum entry.' }
    $expected = $Matches[1]
    $relative = $Matches[2]
    $full = [IO.Path]::GetFullPath((Join-Path $root $relative))
    if (-not $full.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) -or $seen.ContainsKey($relative)) {
        throw "Invalid duplicate or escaping path: $relative"
    }
    $seen[$relative] = $true
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $full).Hash.ToLowerInvariant()
    if ($actual -ne $expected) { throw "Checksum mismatch: $relative" }
}
$required = @('build-info.json', 'asset-manifest.json', 'Install-and-run.ps1', 'laptop.py',
    'wheelhouse/gullyshift-0.10.0-py3-none-any.whl',
    'wheelhouse/glcontext-3.0.0-cp312-cp312-win_amd64.whl',
    'wheelhouse/moderngl-5.13.0-cp312-cp312-win_amd64.whl',
    'wheelhouse/pygame_ce-2.5.3-cp312-cp312-win_amd64.whl')
foreach ($name in $required) { if (-not $seen.ContainsKey($name)) { throw "Missing checksum: $name" } }
$build = Get-Content build-info.json -Raw | ConvertFrom-Json
if ($build.version -ne '0.10.0') { throw 'Incorrect release version.' }
foreach ($name in @('PYTHONPATH','PYTHONHOME','GULLYSHIFT_RENDERER','SDL_VIDEODRIVER','SDL_AUDIODRIVER','LIBGL_ALWAYS_SOFTWARE','MESA_LOADER_DRIVER_OVERRIDE')) {
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}
py -3.12 -I -c "import struct,sys; sys.exit(int(struct.calcsize('P') != 8))"
if ($LASTEXITCODE -ne 0) { throw '64-bit CPython 3.12 required.' }
# Clear this release's private venv only; never delete saved user progress.
py -3.12 -I -m venv --clear .venv
if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 venv failed.' }
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
# Install only the four checksum-verified wheels, not any extra file in wheelhouse.
$wheels = $required | Where-Object { $_ -like 'wheelhouse/*' } | ForEach-Object { Join-Path $root $_ }
& $python -I -m pip install --no-index --no-cache-dir --no-deps @wheels
if ($LASTEXITCODE -ne 0) { throw 'Offline installation failed.' }
& $python -I -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Offline dependency check failed.' }
& $python -I -m gullyshift --package-check package-check.json
if ($LASTEXITCODE -ne 0) { throw 'Installed package integrity failed.' }
$check = Get-Content package-check.json -Raw | ConvertFrom-Json
if ($check.build_sha -ne $build.sha -or $check.manifest_sha256 -ne $build.manifest_sha256) {
    throw 'Installed build identity mismatch.'
}
if ($Diagnostic) {
    & $python -I -m gullyshift --release-check graphics-check.json --capture-dir matched-frames
    if ($LASTEXITCODE) { throw 'Hardware check failed. See graphics-check.json.' }
    & $python -I -m gullyshift --diagnostic-report live-diagnostic.json
} else {
    & $python -I -m gullyshift
}
if ($LASTEXITCODE -ne 0) { throw "GULLYSHIFT exited with code $LASTEXITCODE. See LocalAppData\GullyShift\graphics.log." }
