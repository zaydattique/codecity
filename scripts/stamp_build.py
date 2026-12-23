"""Stamp an exact clean git revision before wheel/frozen packaging."""

import hashlib
import json
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def stamp():
    sha = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    status = subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain"], text=True)
    if status.strip():
        raise RuntimeError("Commit all release sources before packaging")
    manifest = ROOT / "data/asset-manifest.json"
    for name, digest in json.loads(manifest.read_text()).items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Stale resource manifest: {name}")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    data = {
        "version": version,
        "sha": sha,
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
    }
    (ROOT / "data/build-info.json").write_text(json.dumps(data, indent=2) + "\n")
    return data


if __name__ == "__main__":
    print(stamp())
