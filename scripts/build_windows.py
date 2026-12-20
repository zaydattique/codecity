"""Build a Windows executable from a Windows Python environment."""

import os
import subprocess
import sys
from pathlib import Path

if sys.platform != "win32":
    raise SystemExit("Run this script on Windows.")

root = Path(__file__).resolve().parents[1]
subprocess.run(
    [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "GullyShift",
        "--add-data",
        f"{root / 'assets'}{os.pathsep}assets",
        "--add-data",
        f"{root / 'data'}{os.pathsep}data",
        str(root / "scripts" / "launch.py"),
    ],
    cwd=root,
    check=True,
)
