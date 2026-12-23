"""Archive a Python 3.12 Windows x64 wheel set, without network access."""

import argparse
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WHEELS = {
    "glcontext-3.0.0-cp312-cp312-win_amd64.whl": (
        "e80bb37ba727bd20c192f2754aea40c437a7665005c1001c10752f91913964e9"
    ),
    "moderngl-5.13.0-cp312-cp312-win_amd64.whl": (
        "9fa18165d2e1d4c2e7587540fb7938b45f576c66cf14dc2ca672dc63dd124d64"
    ),
    "pygame_ce-2.5.3-cp312-cp312-win_amd64.whl": (
        "914ee1b38ad9c107ac4900aa491e4b0d22a1218645113afdb6028bed799eb27f"
    ),
}
GAME = "gullyshift-0.8.0-py3-none-any.whl"


def bundle(directory, out, revision):
    files = {}
    for name in (*WHEELS, GAME):
        path = directory / name
        data = path.read_bytes()
        if name in WHEELS and hashlib.sha256(data).hexdigest() != WHEELS[name]:
            raise ValueError(f"Wheel checksum mismatch {name}")
        with zipfile.ZipFile(path) as z:
            if z.testzip():
                raise ValueError(f"Invalid wheel {name}")
            if name == GAME:
                for folder in ("assets", "data"):
                    for asset in (ROOT / folder).iterdir():
                        if asset.is_file():
                            key = next(
                                k for k in z.namelist() if k.endswith(f"/{folder}/{asset.name}")
                            )
                            if z.read(key) != asset.read_bytes():
                                raise ValueError(f"Stale {asset}")
                for source in (ROOT / "src/gullyshift").glob("*.py"):
                    if z.read(f"gullyshift/{source.name}") != source.read_bytes():
                        raise ValueError(f"Stale {source}")
        files[f"wheelhouse/{name}"] = data
    files["OFL.txt"] = (ROOT / "assets/OFL.txt").read_bytes()
    for item in ("THIRD_PARTY.txt", "Install-and-run.ps1", "laptop.py"):
        files[item] = (ROOT / "scripts" / item).read_bytes()
    files["README.txt"] = f"""GULLYSHIFT | Windows x64 | {revision}

Extract the complete archive. Requires 64-bit CPython 3.12 with pip and venv.
Open PowerShell inside the extracted folder and run
powershell -NoProfile -ExecutionPolicy Bypass -File .\\Install-and-run.ps1
After setup launch with .\\.venv\\Scripts\\python.exe -m gullyshift
Add --demo for a temporary profile.

W/S accelerate and brake. A/D steer. Space pulls the handbrake.
Left Shift boosts, V looks back, C cycles camera, Escape pauses.
Studio uses F2 for a starter, F3 for theme, F6 to validate and F5 to test.

Hardware OpenGL 3.3 is recommended. Software fallback has simpler art.
Windows hardware performance, physical listening and presentation quality remain open.
The game needs no internet. This is a Python distribution, not a Windows EXE.
""".encode()
    files["SHA256SUMS.txt"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w") as archive:
        for name, data in sorted(files.items()):
            archive.writestr(
                zipfile.ZipInfo(name, (2026, 12, 23, 0, 0, 0)), data, zipfile.ZIP_DEFLATED
            )
    print(hashlib.sha256(out.read_bytes()).hexdigest(), out.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("revision")
    args = parser.parse_args()
    bundle(args.directory, args.out, args.revision)
