# GULLYSHIFT: Drift League

An offline urban arcade racer set on fictional streets inspired by Lahore. The game uses Python, Pygame CE and one mandatory hardware-backed OpenGL 3.3 core ModernGL renderer. There is no software gameplay fallback.

## Current build

Release 0.10.0 uses six original body drawings, instanced planting, shadow maps, wet street reflections and a driving mix generated from RPM, load and slip. See the [visual comparison, performance results and Studio walkthrough](docs/ROAD_TEST.md). Visual acceptance and Windows laptop testing remain open. Local split-screen racing supports independent controls, day and night lighting, rain and sound. Track Studio creates, tests and shares local circuits. Circuit Race has three laps, three AI rivals and four traffic cars. Drift Challenge runs for 90 seconds with traffic and awards a score for sustained slides. Time Trial is a single clear lap. Choose a mode and track from Play. Records show personal bests for each combination.

## Phase 7 driving

The force-based driving model uses a 120 Hz step, automatic gears, progressive tyre grip and per-run damage. Tap Space to initiate a slide, release it and counter-steer. Severe impacts end the run. Settings → Stability enables optional yaw assistance.

See [Phase 7 driving verification](docs/PHASE7_DRIVING_CHECK.md) for traces, the real driving clip and the Windows keyboard playtest. The Windows feel playtest remains open.

## Screenshots

These are historical PR #26 captures. For the 0.10.0 comparison and remaining limitations, see [road test](docs/ROAD_TEST.md).

![Main menu](docs/road-test/menu.jpg)

![Chase camera](docs/road-test/canal_ring-day.jpg)

![Garage](docs/road-test/safar-garage.jpg)

![Local Race](docs/road-test/local.jpg)

The garage includes six original unbranded cars, paint, wheels, decals and persistent performance upgrades. Circuit finishes earn credits. The driving system includes reverse, nitro, checkpoints, drift combos, countdown, pause, restart and two chase camera views and held rear view. Local Race supports two players on one keyboard.

## Offline Windows x64 package

Install 64-bit CPython 3.12 with the Python launcher before going offline. Extract the entire Windows wheel archive into a new folder and open PowerShell in that folder.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-and-run.ps1
```

The installer checks the manifest, creates a local virtual environment and uses only the supplied wheels. Relaunch with `.\.venv\Scripts\python.exe -m gullyshift`. Run `.\.venv\Scripts\python.exe laptop.py` for the ten-minute timed check using a temporary profile. The package contains Python wheels and requires a local interpreter. It is not an EXE. Run the installer with -Diagnostic to collect normal keyboard-play measurements on exit.

## Start or build from a clean Git checkout

Run `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Windows.ps1` with Git and x64 Python 3.12 installed. Append `-Build` for the native Windows EXE builder. First setup downloads pinned dependencies. The installed game works offline.

## Install from source

Use Python 3.12. If `py -3.12 --version` reports no runtime on Windows, install it with

```powershell
winget install --id Python.Python.3.12 --exact --source winget
```

Reopen PowerShell after installation. From the project directory run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe scripts/stamp_build.py
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m gullyshift
```

The installed game runs without internet. High graphics are fixed, at 1280 × 720 by default or native 960 × 540. F11 toggles full screen. Settings → Graphics identifies renderer, build, scene target and last rendered passes. Graphics errors terminate with a diagnostic at %LOCALAPPDATA%\GullyShift\graphics.log. To prepare dependencies for an offline Windows machine, download compatible wheels on a connected Windows machine using Python 3.12, then transfer the project and wheel directory. Editable installation also needs the pinned build tools.

```powershell
python -m pip download --only-binary=:all: pygame-ce==2.5.3 moderngl==5.13.0 glcontext==3.0.0 setuptools==75.8.2 wheel==0.45.1 -d wheelhouse
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse setuptools==75.8.2 wheel==0.45.1 pygame-ce==2.5.3 moderngl==5.13.0 glcontext==3.0.0
.\.venv\Scripts\python.exe -m pip install --no-index --no-build-isolation -e .
```

Settings, controls, garage progress and event records are saved under the user's local application data directory on Windows. Use `--settings PATH` to choose a file. On Linux the default is the XDG config directory.

## Controls

| Action | Player 1 | Player 2 |
| --- | --- | --- |
| Accelerate | W | Up |
| Brake / reverse | S | Down |
| Steer | A / D | Left / Right |
| Drift | Space | Right Ctrl |
| Nitro | Left Shift | Right Shift |
| Camera | C | Period |
| Rear view | Hold V | Hold Slash |

In single-player modes the arrow keys and Right Shift also work with the default Player 1 controls. Pause with Esc and restart with R. Menu selection uses arrows or W / S and Enter or Space.

Choose Local Race in Play for a horizontal split screen. Each player has their own car, camera, controls, lap clock and result. Both use the active garage build with different paint. The race ends when both finish. Local races do not change personal records or garage credits.

Settings includes Lighting, Weather and Controls. Night and rain can be enabled independently. Rain reduces grip and braking. Open Controls to rebind keys for either player. Tab switches players, arrows select an action, Enter waits for a key, and R restores defaults. Bindings must be unique. Esc cancels a pending binding or returns to Settings.

In Play and Records, use Tab to switch between Mode and Track and arrows or WASD to select. In Play, Enter moves focus to Track, then starts the race. Click a mode, track or Start race to use the mouse.

Menu, settings arrows, pause and result options also accept mouse clicks. In Settings use Left / Right or A / D to change the selected value.

## Garage

Open Garage from the main menu. Select a car, then choose Customize, Equip car or Buy car. Use Tab to move between the car list, categories and options. Arrow keys or WASD change the selection. Enter applies the highlighted action. Q and E rotate the preview. Mouse clicks also select options and apply changes.

Career rewards and purchase prices are displayed in the game. The Alto, Wagon and Cultus starter references are free; the three RWD sedan references require earned credits. Engine, handling and brake upgrades have three levels. Paint, wheels and decals are free.

If a garage save is invalid, open Garage and choose Recover garage. Confirm the action to preserve the invalid file as a backup and create a fresh profile.

## Track Studio

Open Track Studio from the main menu. Use the right-hand tools and click the grid. F2 creates an editable starter circuit; F3 selects a city theme; F4 places automatic checkpoints; F6 validates and highlights invalid segments. Tab and Space select and activate tools. Unsaved edits are recovered from a local draft on reopening.

1. Select Road or Curve and place points in driving order. The first point is the start. The route closes automatically.
2. Use Start to move the start and finish line and its starting grid. Use Checkpoint to mark at least two other road points.
3. For a crossing, place Junction at both visits to the same grid point. Crossings without a shared junction fail validation.
4. Place barriers, markets, walls and lamps. Image places a local PNG at the clicked position. Enter its file path when prompted.
5. Move selects an object and then places it at the destination. Delete removes an object. Press R to rotate scenery before placement or while it is selected with Move.
6. Validate checks the route. Test Drive starts a real time trial without saving a record or awarding credits. Pause and select Track Studio to return.

Use the mouse wheel to zoom, middle drag or arrow keys to pan, and Home to fit the grid. F1 opens controls. Ctrl+Z and Ctrl+Y undo and redo. Ctrl+S saves and Ctrl+O opens the track list. F5 starts a test drive. Click the track name to rename it or Width to change road width.

Save writes a validated track to the local GullyShift/tracks directory. Saved tracks appear in Play and Records. Load offers New track and saved tracks. Import reads a JSON file into the editor with a new ID. Export writes a portable JSON file including images. Enter full paths for import, export and images. Replacing unsaved edits requires confirmation.

Images must be non-interlaced 8-bit grayscale, RGB or RGBA PNGs up to 256 x 256 and 256 KB each. A track can contain up to 2 MB of images. Imported images are displayed as scenery and do not have collision. Barriers, walls, markets and lamps have collision.

## Checks

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe scripts/benchmark.py --frames 300
```

Package integrity and graphics are separate. Run the package-only check with
python -m gullyshift --package-check package-check.json. The hardware smoke check is
python -m gullyshift --release-check graphics-check.json. The live interactive check is
python -m gullyshift --diagnostic-report live-diagnostic.json; drive for ten minutes
and quit to save the report. See [High only release](docs/HIGH_ONLY_RELEASE.md).

## Windows executable

On Windows run

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe scripts/build_windows.py
.\dist\GullyShift.exe
```

The script builds a one-file Windows executable, checks frozen extraction and hardware graphics, and writes a versioned ZIP and SHA256 checksum to `dist`. Extract the ZIP and run `GullyShift.exe` on a Windows machine without Python or internet. Build on Windows with 64-bit Python 3.12. The Windows package verification workflow checks only package integrity on a hosted runner. Physical hardware acceptance is separate. Its artifact is available from the workflow run when it succeeds.

## Demo and release checks

Run the repeatable classroom demo with

```powershell
.\.venv\Scripts\python.exe -m gullyshift --demo
# Or run the extracted executable
.\GullyShift.exe --demo
```

The demo opens the menu, garage and Play screen, then drives a real Time Trial with a route-following controller, cycles cameras and shows results. Esc exits the demo. Its saves are isolated from player progress. Allow about 45 seconds for the sequence.

The release check exercises navigation, settings persistence, a real lap, local racing and pause. It writes a JSON report and exits with code 0 on success. Screenshots are optional. Use a writable directory.

```powershell
.\.venv\Scripts\python.exe -m gullyshift --release-check release-check.json --capture-dir captures
Start-Process .\dist\GullyShift.exe -ArgumentList "--release-check `"$PWD\release-check.json`"" -Wait
Get-Content .\release-check.json
```

Only --package-check can run without graphics. --release-check requires a visible hardware-backed window. The diagnostic clips use isolated saves.

Linux can verify its own native build with `python scripts/freeze.py --verify`. It cannot produce a Windows executable. Run the benchmark on the actual laptop to check its performance. Recorded results and limitations are in PROJECT_HISTORY.md.

## Project documents

PROJECT_PLAN.md defines phase acceptance. FILE_MAP.md describes the source tree. PROJECT_HISTORY.md records completed work and test conditions.

## Driving and roster upgrade

Phase 8 added a chase-view visual and audio slice. Phase 9 adds six distinct vehicle profiles and original meshes, garage upgrades and save migration. See [vehicle verification](docs/PHASE9_ROSTER.md) for captures, references and measured handling. Native audio, subjective handling and laptop performance still need owner verification. Phase 10 adds four city circuits inspired by Lahore, Karachi, Islamabad and Murree. See [city verification](docs/PHASE10_CITIES.md) for routes, visuals, limitations and benchmarks.

## Career

Open Career to select a city event or Drift Practice. Use Tab, arrows and Enter to select, and Esc to return. Play also supports all tracks. In Circuit Race, use [ and ] to change rival difficulty. Results show earned credits and the wallet. Garage purchases and medals persist locally. Custom tracks, test drives, demo and local races do not award career credits.

Run `python scripts/verify_career.py` for an isolated career playthrough. See [career verification](docs/PHASE11_CAREER.md) for scoring and test limits.

## Renderer and native diagnostics

All normal launches require the same hardware OpenGL core renderer. Old backend overrides have no effect. Run the following command from the extracted Windows offline package to verify installed resources, run native graphics checks with separate captures, then play normally and write uncaptured timings when you quit.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-and-run.ps1 -Diagnostic
```

Keep package-check.json, graphics-check.json, matched-frames, live-diagnostic.json and the app's graphics.log. Test physical sound and both keyboards' bindings on the laptop. For optional 1080p measurements run `.\.venv\Scripts\python.exe -I laptop.py --full-hd`.

Use `python scripts/film.py lap.mp4` for an uninterrupted simulation-clock export with game audio and a CSV trace. See [road test](docs/ROAD_TEST.md) for the city, recovery and Studio captures. The older ffmpeg capture command produces a silent diagnostic video and screenshots via `python scripts/verify_upgrade.py --capture qa-captures`. The normal game has no ffmpeg dependency. The measured Linux CPU OpenGL adapter missed the performance target. The capture is not evidence of physical laptop FPS or audio quality.
