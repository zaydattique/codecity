"""Separate package-integrity checks from hardware-only graphics checks."""

import importlib
import json
import statistics
import tempfile
import traceback
from collections import defaultdict
from pathlib import Path

import moderngl
import pygame

from gullyshift.app import Game
from gullyshift.config import HIGH, Settings, load_settings
from gullyshift.demo import Demo, isolated_settings, press
from gullyshift.diagnostics import graphics_info, require_hardware, verify_resources
from gullyshift.garage import Appearance
from gullyshift.gl_renderer import Mesh
from gullyshift.meshpack import load
from gullyshift.physics import Input
from gullyshift.resources import font_bytes, resource_root
from gullyshift.track import load_tracks


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def package_checks():
    identity = verify_resources()
    # Import native modules from the installed/frozen runtime, not a source checkout.
    importlib.import_module("moderngl.mgl")
    importlib.import_module(
        "glcontext.wgl" if __import__("sys").platform == "win32" else "glcontext.x11"
    )
    require(bool(font_bytes()), "Font decode failed")
    for i in range(6):
        require(bool(load(Mesh(), Appearance(body=i)).indices), f"Body {i} decode failed")
    image = pygame.image.load(resource_root() / "assets" / "directions.png")
    require(image.get_size() == (256, 1536), "Sign atlas dimensions")
    require(len(load_tracks()) == 6, "Track decode failed")
    return identity


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def summarise_samples(samples):
    groups = defaultdict(list)
    for sample in samples:
        if sample["timer_sample"]:
            continue
        key = (tuple(sample["output"]), sample["local"], sample["wet"], sample["night"])
        groups[key].append(sample["frame_ms"])
    summaries = []
    for (size, local, wet, night), times in groups.items():
        ordered = sorted(times)
        summaries.append(
            {
                "output": size,
                "local": local,
                "wet": wet,
                "night": night,
                "frames": len(times),
                "driving_seconds": round(sum(times) / 1000, 3),
                "fps": round(1000 / statistics.mean(times), 2),
                "p95_ms": round(ordered[round(0.95 * (len(ordered) - 1))], 3),
            }
        )
    return summaries


def run_package_check(report_path: Path) -> bool:
    report = {"gate": "package only", "passed": False, "graphics_passed": False}
    try:
        report.update(package_checks())
        report["passed"] = True
    except Exception:
        report["error"] = traceback.format_exc()
    write_report(report_path, report)
    return report["passed"]


def check_view(game, info, day, wet):
    """Validate actual shader state independently from the adapter gate."""
    gpu = game.gpu
    require(
        gpu.program["quality"].value == gpu.post["quality"].value == HIGH,
        "High uniforms missing",
    )
    require(
        gpu.depth.filter == (moderngl.LINEAR, moderngl.LINEAR)
        and gpu.depth.compare_func in ("<", "<="),
        "Shadow filtering missing",
    )
    for tex in (gpu.grain, gpu.atlas):
        require(
            tex.filter == (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR),
            "Mip filtering missing",
        )
        require(
            tex.anisotropy >= min(4, gpu.ctx.max_anisotropy),
            "Anisotropic filtering missing",
        )
    require(not day or gpu.program["shadows"].value == 1, "Daylight shadows disabled")
    require(
        not wet or (gpu.program["mirrors"].value == 1 and gpu.program["mirrorScale"].value == 1.0),
        "Full wet reflection missing",
    )
    w, h = game.viewport.size
    require(info["scene"] == [w, h], "Scene target not native output resolution")
    passes = info["passes"]
    require(passes["high"] and passes["antialias"] and passes["effects"], "High passes missing")
    require(not day or passes["shadow"], "Daylight shadow missing")
    require(not wet or passes["reflection"], "Wet reflection missing")
    require(info["shadow_size"] == [1024, 1024], "Shadow size changed")
    require(info["reflection_size"] == [640, 360], "Reflection size changed")


def run_check(report_path: Path, capture_dir: Path | None = None) -> bool:
    report = {
        "gate": "hardware graphics smoke",
        "passed": False,
        "checks": [],
        "full_interactive_acceptance": False,
    }
    game = None

    def draw(name, *, drive=False, day=False, wet=False):
        game.draw(capture=bool(capture_dir))
        require_hardware(game.gpu.ctx)
        info = graphics_info(game)
        require(game.settings.quality == HIGH, "Non-High graphics")
        require(info["backend_switches"] == 0, "Backend change")
        if drive:
            check_view(game, info, day, wet)
        report["checks"].append({"name": name, "graphics": info})
        if capture_dir:
            capture_dir.mkdir(parents=True, exist_ok=True)
            pygame.image.save(game.capture_surface(), str(capture_dir / f"{name}.png"))

    try:
        report.update(package_checks())
        pygame.display.init()
        pygame.font.init()
        require(
            pygame.display.get_driver() not in ("dummy", "offscreen"),
            "A real hardware-backed window is required for the graphics gate",
        )
        with tempfile.TemporaryDirectory(prefix="gullyshift-check-") as directory:
            path = isolated_settings(directory)
            game = Game(Settings(volume=0), path)
            draw("01-menu")
            game.selected = 1
            game.activate()
            for i, spec in enumerate(game.catalog):
                game.garage.index = i
                game.garage.sync_option()
                game.garage.angle = 0.55
                draw(f"02-garage-{spec.id}")
                game.garage.category = 2
                game.garage.option = 2
                draw(f"02-decal-{spec.id}")
                require(spec.body in game.gpu.cars, "Missing packed garage body")
            press(game, pygame.K_ESCAPE)
            game.selected = 2
            game.activate()
            press(game, pygame.K_RIGHT)
            require(load_settings(path).resolution == 1, "Resolution did not persist")
            draw("03-settings")
            press(game, pygame.K_ESCAPE)
            game.selected = 4
            game.activate()
            draw("04-studio")
            game.studio.starter()
            game.studio_result(game.studio.action("Test Drive"))
            require(game.screen == "drive" and game.test_track, "Studio test drive unavailable")
            draw("04-studio-drive", drive=True, day=True)
            game.return_from_drive()
            game.leave_studio()
            for resolution in (1, 0):
                if game.settings.resolution != resolution:
                    game.settings.resolution = resolution
                    game.open_display((1280, 720))
                for index, track in enumerate(game.tracks):
                    game.event_track = index
                    game.event_mode = 2
                    game.settings.lighting = 0
                    game.settings.rain = False
                    game.start()
                    game.race.countdown = 0
                    for _ in range(180):
                        game.update(1 / 60, Input(throttle=1))
                    draw(f"{resolution}-{track.id}-day", drive=True, day=True)
                    game.settings.lighting = 1
                    game.settings.rain = True
                    game.start()
                    game.race.countdown = 0
                    for _ in range(180):
                        game.update(1 / 60, Input(throttle=1))
                    draw(f"{resolution}-{track.id}-wet", drive=True, wet=True)
            game.event_mode = 2
            game.event_track = 0
            game.settings.lighting = 0
            game.settings.rain = False
            game.screen = "menu"
            game.event_track = 0
            demo = Demo(game)
            for _ in range(60 * 90):
                demo.update(1 / 60)
                if demo.done:
                    break
            require(demo.done and game.race.completed == 1, "Simulation lap incomplete")
            report["demo_lap_seconds"] = round(game.race.elapsed, 3)
            draw("06-results")
            game.event_mode = 3
            game.settings.rain = True
            game.start()
            game.screen = "pause"
            before = [car.position.copy() for car in game.session.cars]
            game.update(0.1, Input(throttle=1), Input(throttle=1))
            require(before == [car.position for car in game.session.cars], "Pause advanced cars")
            game.screen = "drive"
            draw("07-local")
            require(game.gpu.target.size == (1280, 360), "Split scene not native resolution")
            require(len(game.gpu.frame_views) == 2, "Missing view")
            for size, passes in game.gpu.frame_views:
                require(
                    size == (1280, 360)
                    and all(passes[k] for k in ("reflection", "high", "antialias", "effects")),
                    "Incomplete split-screen passes",
                )
            report["passed"] = True
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        if game is not None and game.gpu is not None:
            game.gpu.release()
        pygame.quit()
        write_report(report_path, report)
    return report["passed"]
