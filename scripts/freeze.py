"""Build and verify a native standalone release with PyInstaller."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--verify", action="store_true", help="Run the frozen release check")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gullyshift-build-") as directory:
        temp = Path(directory)
        command = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onefile",
            "--collect-submodules",
            "glcontext",
            "--name",
            "GullyShift",
            "--paths",
            str(ROOT / "src"),
            "--distpath",
            str(temp / "dist"),
            "--workpath",
            str(temp / "work"),
            "--specpath",
            str(temp / "spec"),
            "--add-data",
            f"{ROOT / 'assets'}{os.pathsep}assets",
            "--add-data",
            f"{ROOT / 'data'}{os.pathsep}data",
        ]
        if sys.platform == "win32":
            command.append("--windowed")
        command.append(str(ROOT / "scripts" / "launch.py"))
        subprocess.run(command, cwd=ROOT, check=True)
        name = "GullyShift.exe" if sys.platform == "win32" else "GullyShift"
        executable = temp / "dist" / name
        if args.verify:
            report = temp / "release-check.json"
            env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
            # Avoid resolving resources from the source tree or a development environment.
            env.pop("PYTHONPATH", None)
            env.pop("PYTHONHOME", None)
            result = subprocess.run(
                [str(executable), "--release-check", str(report)],
                cwd=temp,
                env=env,
                timeout=180,
                check=False,
            )
            if not report.exists():
                raise RuntimeError(f"Frozen check produced no report, exit {result.returncode}")
            data = json.loads(report.read_text(encoding="utf-8"))
            shutil.copy2(report, output / report.name)
            if result.returncode or not data.get("passed"):
                raise RuntimeError(f"Frozen check failed. See {output / report.name}")
        shutil.copy2(executable, output / name)
    license_path = ROOT / "assets" / "OFL.txt"
    guide = ROOT / "scripts" / "RELEASE.txt"
    digest = hashlib.sha256((output / name).read_bytes()).hexdigest()
    checksum = f"{digest}  {name}\n"
    (output / "SHA256SUMS.txt").write_text(checksum, encoding="utf-8")
    archive = output / f"GullyShift-{sys.platform}-{platform.machine()}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.write(output / name, name)
        bundle.write(license_path, "OFL.txt")
        bundle.write(guide, "RELEASE.txt")
        pygame_license = importlib.metadata.distribution("pygame-ce").locate_file(
            "pygame/docs/generated/LGPL.txt"
        )
        bundle.write(pygame_license, "Pygame-LGPL.txt")
        for dependency in ("moderngl", "glcontext"):
            dist = importlib.metadata.distribution(dependency)
            license_file = next(item for item in dist.files if item.name.upper() == "LICENSE")
            bundle.write(dist.locate_file(license_file), f"{dependency}-LICENSE.txt")
        bundle.write(ROOT / "scripts" / "THIRD_PARTY.txt", "THIRD_PARTY.txt")
        bundle.writestr("SHA256SUMS.txt", checksum)
    print(f"Release: {archive}")


if __name__ == "__main__":
    main()
