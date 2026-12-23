param([switch]$Build)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
foreach ($key in 'PYTHONPATH','PYTHONHOME','GULLYSHIFT_RENDERER','SDL_VIDEODRIVER','SDL_AUDIODRIVER','LIBGL_ALWAYS_SOFTWARE','MESA_LOADER_DRIVER_OVERRIDE') {
    Remove-Item "Env:$key" -ErrorAction SilentlyContinue
}
py -3.12 -I -c "import struct,sys; sys.exit(int(struct.calcsize('P') != 8))"
if ($LASTEXITCODE) { throw 'Install x64 CPython 3.12 with its py launcher.' }
py -3.12 -I -m venv .release-venv
if ($LASTEXITCODE) { throw 'Virtual environment setup failed.' }
$python = Join-Path $PWD '.release-venv\Scripts\python.exe'
& $python scripts/stamp_build.py
if ($LASTEXITCODE) { throw 'Use a clean Git checkout.' }
if ($Build) {
    & $python -I -m pip install -r requirements-build.txt
    if ($LASTEXITCODE) { throw 'Build dependencies failed.' }
    & $python scripts/build_windows.py
} else {
    & $python -I -m pip install -e .
    if ($LASTEXITCODE) { throw 'Source installation failed.' }
    & $python -I -m gullyshift
}
exit $LASTEXITCODE
