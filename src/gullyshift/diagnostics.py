"""Fail-closed graphics diagnostics and bundled asset identity."""

import hashlib
import json
import logging
import subprocess
import sys

import pygame

from gullyshift.config import HIGH, settings_path
from gullyshift.resources import resource_root

VERSION = "0.10.0"
SOFTWARE_MARKERS = (
    "llvmpipe",
    "softpipe",
    "software",
    "basic render",
    "gdi generic",
    "swiftshader",
    "swrast",
    "lavapipe",
    "microsoft basic",
    "mesa offscreen",
    "warp",
)


def require_hardware(ctx):
    info = ctx.info
    adapter = info.get("GL_RENDERER", "")
    vendor = info.get("GL_VENDOR", "")
    version = info.get("GL_VERSION", "")
    if (
        ctx.version_code < 330
        or not adapter
        or not vendor
        or any(marker in f"{vendor} {adapter}".lower() for marker in SOFTWARE_MARKERS)
        or not info.get("GL_CONTEXT_PROFILE_MASK", 0) & 1
    ):
        raise RuntimeError(
            f"Hardware OpenGL 3.3 core required: {vendor} / {adapter} / {version}. "
            "Install the Intel, AMD or NVIDIA graphics driver and select the hardware GPU."
        )


def verify_resources():
    root = resource_root()
    path = root / "data" / "asset-manifest.json"
    expected = json.loads(path.read_text(encoding="utf-8"))
    required = {
        "assets/barlow-bold.b85",
        "assets/OFL.txt",
        "assets/aggregate.rgba",
        "assets/directions.png",
        *(f"assets/body-{i}.gsm" for i in range(6)),
        "data/cars.json",
        "data/career.json",
        "data/canal_ring.json",
        "data/walled_bazaar.json",
        "data/ring_express.json",
        "data/karachi_seafront.json",
        "data/islamabad_margalla.json",
        "data/murree_hill.json",
    }
    if set(expected) != required:
        raise ValueError("Incomplete asset manifest")
    for name, digest in expected.items():
        asset = root / name
        if not asset.is_file():
            raise FileNotFoundError(f"Missing resource: {name}")
        if hashlib.sha256(asset.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Corrupt resource: {name}")
    # Packaged builds include an immutable build stamp. Source checkouts use git.
    stamp = root / "data" / "build-info.json"
    if (root / ".git").exists():
        sha = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
    elif stamp.is_file():
        build = json.loads(stamp.read_text(encoding="utf-8"))
        if build["version"] != VERSION:
            raise ValueError("Version/build stamp mismatch")
        sha = build["sha"]
        if build["manifest_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError("Build stamp asset manifest mismatch")
    else:
        raise ValueError("Missing packaged build stamp")
    if len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        raise ValueError("Invalid build SHA")
    return {
        "version": VERSION,
        "build_sha": sha,
        "manifest_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def graphics_info(game):
    gpu = game.gpu
    info = gpu.ctx.info
    return {
        **game.asset_identity,
        "backend": "ModernGL",
        "gl_vendor": info["GL_VENDOR"],
        "gl_renderer": info["GL_RENDERER"],
        "gl_version": info["GL_VERSION"],
        "configured_profile": "High" if game.settings.quality == HIGH else "Invalid",
        "effective_profile": "High" if gpu.last_passes.get("high", True) else "Invalid",
        "output": list(pygame.display.get_window_size()),
        "scene": list(gpu.target.size) if gpu.target else None,
        "passes": gpu.last_passes,
        "shadow_size": list(gpu.depth.size),
        "reflection_size": list(gpu.reflected.size),
        "backend_switches": game.backend_switches,
        "context_rebuilds": game.context_rebuilds,
        "fps": game.fps,
        "frame_ms": game.frame_ms,
    }


def log_path():
    return settings_path().with_name("graphics.log")


def logger():
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    result = logging.getLogger("gullyshift.graphics")
    if not result.handlers:
        from logging.handlers import RotatingFileHandler

        handler = RotatingFileHandler(path, maxBytes=524288, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        result.addHandler(handler)
        result.setLevel(logging.INFO)
    return result


def log_graphics(game):
    logger().info("%s", json.dumps(graphics_info(game)))


def log_failure(exc):
    path = log_path()
    try:
        logger().exception("High graphics launch or drawing failed")
    except OSError:
        pass
    message = (
        "GULLYSHIFT requires hardware OpenGL 3.3 core and High graphics. "
        "Install/update your GPU vendor driver, select the hardware GPU in Windows graphics "
        "settings, and restart. Reinstall if the log reports missing or corrupt assets.\n\n"
        f"{exc}\n\nLog: {path}"
    )
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "GULLYSHIFT graphics error", 0x10)
    elif sys.stderr is not None:
        print(message, file=sys.stderr)
