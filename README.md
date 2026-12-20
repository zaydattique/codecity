# GULLYSHIFT: Drift League

An offline urban arcade racer set on fictional streets inspired by Lahore. The game uses Python, Pygame CE and a cached isometric street renderer.

## Current build

Phase 1 includes a three-lap Canal Ring circuit with a countdown, ordered checkpoints, lap timing, drift scoring, combos, nitro and local personal bests. Drive in isometric, chase or close view, or hold the rear view key. Braking engages reverse after a short hold at rest. The game includes bounded tyre marks, smoke and impact shake in the isometric view.

Garage, rivals, additional tracks and Track Studio remain planned. Personal records are saved beside the settings file.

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

Settings are saved under the user's local application data directory on Windows. Use `--settings PATH` to choose a file. On Linux the default is the XDG config directory.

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

Menu, settings arrows, pause and result options also accept mouse clicks. In Settings use Left / Right or A / D to change the selected value.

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
