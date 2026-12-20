# GULLYSHIFT: Drift League

An offline urban arcade racer set on fictional streets inspired by Lahore. The game uses Python, Pygame CE and a cached isometric street renderer.

## Current build

Phase 3 includes three tracks and three playable modes. Circuit Race has three laps, three AI rivals and four traffic cars. Drift Challenge runs for 90 seconds with traffic and awards a score for sustained slides. Time Trial is a single clear lap. Choose a mode and track from Play. Records show personal bests for each combination.

The garage includes three fictional cars, paint, wheels, decals and persistent performance upgrades. Circuit finishes earn credits. The driving system includes reverse, nitro, checkpoints, drift combos, countdown, pause, restart and three camera views. Track Studio and local multiplayer remain planned.

## Install

Use Python 3.12. If `py -3.12 --version` reports no runtime on Windows, install it with

```powershell
winget install --id Python.Python.3.12 --exact --source winget
```

Reopen PowerShell after installation. From the project directory run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m gullyshift
```

The installed game runs without internet. To prepare dependencies for an offline Windows machine, download compatible wheels on a connected Windows machine using Python 3.12, then transfer the project and wheel directory. Editable installation also needs the pinned build tools.

```powershell
python -m pip download --only-binary=:all: pygame-ce==2.5.3 setuptools==75.8.2 wheel==0.45.1 -d wheelhouse
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse setuptools==75.8.2 wheel==0.45.1 pygame-ce==2.5.3
.\.venv\Scripts\python.exe -m pip install --no-index --no-build-isolation -e .
```

Settings, garage progress and event records are saved under the user's local application data directory on Windows. Use `--settings PATH` to choose a file. On Linux the default is the XDG config directory.

## Controls

| Action | Keys |
| --- | --- |
| Menu selection | Up / Down or W / S |
| Select | Enter or Space |
| Accelerate | W or Up |
| Brake / reverse | S or Down, hold at rest for reverse |
| Steer | A / D or Left / Right |
| Handbrake / drift | Space |
| Nitro | Hold Shift |
| Cycle camera | C |
| Rear view | Hold V |
| Pause or back | Esc |
| Restart drive | R |

In Play and Records, use Tab to switch between Mode and Track and arrows or WASD to select. In Play, Enter moves focus to Track, then starts the race. Click a mode, track or Start race to use the mouse.

Menu, settings arrows, pause and result options also accept mouse clicks. In Settings use Left / Right or A / D to change the selected value.

## Garage

Open Garage from the main menu. Select a car, then choose Customize, Equip car or Buy car. Use Tab to move between the car list, categories and options. Arrow keys or WASD change the selection. Enter applies the highlighted action. Q and E rotate the preview. Mouse clicks also select options and apply changes.

Finishing a circuit awards 250 CR plus a drift bonus of up to 150 CR. Badal R requires one finish and 350 CR. Safar GT requires three finishes and 800 CR. Engine, handling and brake upgrades have three levels. Paint, wheels and decals are free.

If a garage save is invalid, open Garage and choose Recover garage. Confirm the action to preserve the invalid file as a backup and create a fresh profile.

## Checks

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe scripts/benchmark.py --frames 300
```

For a headless smoke check on any supported platform, set SDL_VIDEODRIVER and SDL_AUDIODRIVER to `dummy`, then run `python -m gullyshift --frames 5`. The benchmark accepts `--headless` and `--output PATH`. Recorded measurements and limitations are in PROJECT_HISTORY.md.

## Windows executable

On Windows run

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe scripts/build_windows.py
.\dist\GullyShift.exe
```

The build script uses PyInstaller and bundles the game resources. Native Windows packaging and laptop performance still require verification.

## Project documents

PROJECT_PLAN.md defines phase acceptance. FILE_MAP.md describes the source tree. PROJECT_HISTORY.md records completed work and test conditions.
