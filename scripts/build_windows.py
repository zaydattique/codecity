"""Build a Windows executable and run its isolated release check."""

import argparse
import platform
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("Run this script on Windows.")
    if (
        platform.machine().lower() not in ("amd64", "x86_64")
        or sys.maxsize <= 2**32
        or sys.version_info[:2] != (3, 12)
    ):
        raise SystemExit("Use Windows x64 and 64-bit Python 3.12.")
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--package-only",
        action="store_true",
        help="Build and check assets; hardware acceptance remains pending",
    )
    args = parser.parse_args()
    subprocess.run(
        [sys.executable, str(Path(__file__).with_name("freeze.py"))]
        + ([] if args.package_only else ["--verify"]),
        check=True,
    )
