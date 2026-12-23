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

from stamp_build import stamp

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--verify", action="store_true", help="Run the frozen release check")
    args = parser.parse_args()
    build = stamp()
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
            "--collect-all",
            "glcontext",
            "--collect-all",
            "moderngl",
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
        for gate, flag in [("package-check", "--package-check")] + (
            [("graphics-check", "--release-check")] if args.verify else []
        ):
            report = temp / f"{gate}.json"
            env = dict(os.environ)
            # Do not inherit renderer or Python environment overrides.
            for key in (
                "PYTHONPATH",
                "PYTHONHOME",
                "GULLYSHIFT_RENDERER",
                "SDL_VIDEODRIVER",
                "SDL_AUDIODRIVER",
                "LIBGL_ALWAYS_SOFTWARE",
                "MESA_LOADER_DRIVER_OVERRIDE",
            ):
                env.pop(key, None)
            if gate == "package-check":
                env["SDL_VIDEODRIVER"] = "dummy"
                env["SDL_AUDIODRIVER"] = "dummy"
            result = subprocess.run(
                [str(executable), flag, str(report)],
                cwd=temp,
                env=env,
                timeout=300,
                check=False,
            )
            if not report.exists():
                raise RuntimeError(f"Frozen {gate} produced no report, exit {result.returncode}")
            data = json.loads(report.read_text(encoding="utf-8"))
            shutil.copy2(report, output / report.name)
            if (
                data.get("build_sha") != build["sha"]
                or data.get("manifest_sha256") != build["manifest_sha256"]
            ):
                raise RuntimeError(f"Frozen {gate} identity mismatch. See {output / report.name}")
            if result.returncode or not data.get("passed"):
                raise RuntimeError(f"Frozen {gate} failed. See {output / report.name}")
        shutil.copy2(executable, output / name)
    license_path = ROOT / "assets" / "OFL.txt"
    guide = ROOT / "scripts" / "RELEASE.txt"
    digest = hashlib.sha256((output / name).read_bytes()).hexdigest()
    checksum = f"{digest}  {name}\n"
    (output / "SHA256SUMS.txt").write_text(checksum, encoding="utf-8")
    archive = output / f"GullyShift-{build['version']}-{sys.platform}-{platform.machine()}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.write(output / name, name)
        bundle.write(license_path, "OFL.txt")
        bundle.write(guide, "RELEASE.txt")
        bundle.write(ROOT / "data/build-info.json", "build-info.json")
        bundle.write(ROOT / "data/asset-manifest.json", "asset-manifest.json")
        bundle.write(output / "package-check.json", "package-check.json")
        if args.verify:
            bundle.write(output / "graphics-check.json", "graphics-check.json")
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
