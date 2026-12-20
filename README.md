# GULLYSHIFT: Drift League

An offline urban arcade racer set on fictional streets inspired by Lahore. The game uses Python, Pygame CE and a cached isometric street renderer.

## Current build

Phase 0 includes a working title menu, Canal Ring driving prototype, acceleration, braking, steering, handbrake, road collisions, a follow camera and pause/restart. Resolution, graphics quality and volume persist locally. The title art and street geometry are original. The bundled Barlow Condensed font is distributed under the SIL Open Font License in assets/OFL.txt.

Race rules, laps, rivals, garage, records and Track Studio are planned for later phases. The driving prototype does not award race results.

## Install

Use Python 3.12. From PowerShell in the project directory run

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
| Brake | S or Down |
| Steer | A / D or Left / Right |
| Handbrake | Space |
| Pause or back | Esc |
| Restart drive | R |

Menu items and settings arrows also accept mouse clicks. In Settings use Left / Right or A / D to change the selected value.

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
