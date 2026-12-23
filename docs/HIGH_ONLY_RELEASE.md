# High-only release 0.10.0

Starts from remote main 380b4b9 (PR #26). The automatic renderer selection and
draw-exception downgrade are replaced with mandatory hardware OpenGL 3.3 core.
Normal Python and frozen entry points use the same Game/Renderer code. Missing
or corrupt assets, driver errors and shader errors fail visibly. A resize/restore
draw-context error may trigger one rebuild of the same renderer, never another backend.

High (historically quality=1) is the only accepted setting. Old quality values
are migrated on loading and saved on normal launch. Resolution, volume, controls,
garage, credits, records and custom tracks are not reset. Default is native
1280 x 720; 960 x 540 is also native High. The scene target matches the visible
viewport (half-height for each split-screen view). F11 toggles full screen.
Alt-Tab pauses driving instead of feeding stale input.

Six newly baked GSM bodies use the PR #26 asphalt map and direction atlas. Paint
and decal operations use the packed geometry via shader parameters. Day/night,
wet reflections, 1024-square daylight shadow, High resolve, wheel, damage and
effect paths remain. Wheel speeds, steering, surface response and engine synthesis are refined.
Archived art tools live outside the shipped package.

## Performance scope

Cache immutable world batches by track identity, vehicle bodies by body rather
than appearance, and up to four native scene targets by dimensions. Avoid unused
SDL scene surfaces and reuse exactly unchanged shadow caster state. Existing
instanced plants, cell culling and streaming effect buffers remain. Wet reflection
and near-car detail remain enabled. No physical GPU is exposed in the current
Linux environment. Full city mesh pre-baking to disk, broader prop instancing
and additional GPU-specific tuning are not certified here.

Normal --diagnostic-report collects wall-clock update/draw/presentation samples
while a human drives, with periodic GPU timer queries where supported. Query
samples are marked and excluded from summary FPS/p95. No capture readback in
that path. The existing 120 Hz physics/catch-up, real input and sound remain.
A simulation-time recording is not throughput evidence.

## Build and checks

On an x64 Windows machine with Python 3.12 from the clean release checkout:

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe scripts/stamp_build.py
    .\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
    .\.venv\Scripts\python.exe scripts/build_windows.py

This makes a onefile PyInstaller EXE, with native GL extensions and local
resources. The builder checks extraction and requires hardware graphics smoke
before the ZIP is emitted. For a hosted non-GPU runner, use
scripts/build_windows.py --package-only; do not call that artifact GPU-validated.
Source, wheel and EXE identity uses the clean git SHA and asset manifest. The
offline Python ZIP is separate and requires 64-bit Python 3.12.

    powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-and-run.ps1

The installer clears only the private release venv, verifies the checksums,
installs pinned wheels, validates module imports/resources and SHA, then starts
the installed mandatory High game. A standalone EXE needs no Python.

## Physical hardware acceptance

For each of source, clean offline wheel, and actual frozen Windows EXE, execute
--release-check graphics-check.json --capture-dir matched-frames using separate
report directories. It refuses SDL dummy/offscreen and known CPU GL adapters,
checks both resolutions, native target size, filtered shadow/reflection targets,
High passes, all cities, garage and split-screen. This smoke check includes
isolated simulated lap state and is not a human acceptance test.

Then play using normal controls at least ten minutes, without capture overhead:

    .\.venv\Scripts\python.exe -I -m gullyshift --diagnostic-report live-diagnostic.json
    .\GullyShift.exe --diagnostic-report live-diagnostic-exe.json

Choose the same route/car/lighting/weather/FOV/close chase camera as PR #26
recordings. Compare matched views at 960 x 540, then repeat at 1280 x 720.
Include dry daylight, wet night, six Garage previews with cosmetics, all cities,
split-screen, resolution changes, window resizing/F11/Alt-Tab, drift recovery,
severe impact/restart, audio, earned credits, saved settings and a user-created
Studio test drive. Return both live diagnostic JSONs, graphics-check JSONs,
graphics.log and a short screen recording of actual keyboard play.
720p target: 60 FPS/p95 <=20 ms. Split-screen target: 30 FPS.
Physical Windows GPU, actual EXE launch, keyboard/audio and matched-view human
acceptance cannot be established by Linux or package checks.


## Historical 0.9.0 isolated evidence

The development suite run passed 178 tests; the test-only SDL double verifies
UI and simulation dispatch rather than rendered graphics. The explicit GL lab
ran on Linux Mesa llvmpipe (not a valid production graphics adapter).
Matched offscreen PR #26 versus 0.9.0 runs at 960 x 540 with the same Safar
appearance, route, input trace, camera and weather produced exactly equal
RGB channels for Lahore daylight (45 km/h) and Karachi wet night (41 km/h).
This comparison is isolated, not Windows interactive acceptance.

## Current verification

Use `powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-and-run.ps1 -Diagnostic` from the extracted 0.10.0 archive. This installs into a fresh private environment, runs package checks, runs the hardware gate and takes matched frames before starting uncaptured interactive diagnostics. Drive normally and quit to write the report. Keep the three JSON reports, matched-frames and the local graphics log. The hardware check inspects real High uniforms, mipmap filters, shadows, wet reflection scale, both split-screen passes, Studio and the six Garage models. If it fails, keep the error report.

The optional laptop.py --full-hd adds a fifth automated run. This is separate from the human driving check. The 0.10.0 offscreen results and capture limitations are at the top of [the road test](ROAD_TEST.md).
