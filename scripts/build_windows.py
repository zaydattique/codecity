"""Build a Windows executable and run its isolated release check."""

import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("Run this script on Windows.")
    subprocess.run(
        [sys.executable, str(Path(__file__).with_name("freeze.py")), "--verify"],
        check=True,
    )
