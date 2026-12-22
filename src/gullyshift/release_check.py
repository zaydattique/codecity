"""Exercise the installed or frozen game and write evidence to an explicit path."""

import json
import platform
import tempfile
import traceback
from pathlib import Path

import pygame

from gullyshift.app import Game
from gullyshift.config import Settings, load_settings
from gullyshift.demo import Demo, isolated_settings, press
from gullyshift.physics import Input
from gullyshift.resources import resource_root


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run_check(report_path: Path, capture_dir: Path | None = None) -> bool:
    report = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "pygame": pygame.version.ver,
        "checks": [],
        "passed": False,
    }

    def record(name):
        report["checks"].append(name)

    def capture(game, name):
        game.draw(capture=bool(capture_dir))
        if capture_dir:
            capture_dir.mkdir(parents=True, exist_ok=True)
            pygame.image.save(game.capture_surface(), str(capture_dir / f"{name}.png"))

    try:
        pygame.display.init()
        pygame.font.init()
        report["video_driver"] = pygame.display.get_driver()
        root = resource_root()
        for name in (
            "assets/barlow-bold.b85",
            "assets/OFL.txt",
            "data/cars.json",
            "assets/aggregate.rgba",
            "assets/directions.png",
            *(f"assets/body-{i}.gsm" for i in range(6)),
        ):
            require((root / name).is_file(), f"Missing resource: {name}")
        record("bundled resources")
        with tempfile.TemporaryDirectory(prefix="gullyshift-check-") as directory:
            path = isolated_settings(directory)
            game = Game(Settings(quality=0, volume=0), path)
            report["initial_renderer"] = (
                game.gpu.ctx.info["GL_RENDERER"] if game.gpu else "SDL software"
            )
            capture(game, "01-menu")
            press(game, pygame.K_DOWN)
            press(game, pygame.K_RETURN)
            require(game.screen == "garage", "Garage did not open")
            capture(game, "02-garage")
            press(game, pygame.K_ESCAPE)
            game.selected = 2
            press(game, pygame.K_RETURN)
            press(game, pygame.K_RIGHT)
            require(load_settings(path).resolution == 1, "Settings did not persist")
            capture(game, "03-settings")
            record("garage and settings persistence")
            press(game, pygame.K_ESCAPE)
            game.selected = 4
            press(game, pygame.K_RETURN)
            require(game.screen == "studio", "Track Studio did not open")
            capture(game, "04-studio")
            press(game, pygame.K_ESCAPE)
            if game.screen == "studio":
                # Escape can close a Studio dialog before leaving the editor.
                press(game, pygame.K_ESCAPE)
            require(game.screen == "menu", "Track Studio did not close")
            record("Track Studio navigation")
            # Recreate at the smaller saved resolution and low quality.
            # SDL owns a single current GL context; release it before replacement.
            if game.gpu:
                game.gpu.release()
                game.gpu = None
            pygame.display.quit()
            pygame.display.init()
            game = Game(load_settings(path), path)
            report["small_renderer"] = (
                game.gpu.ctx.info["GL_RENDERER"] if game.gpu else "SDL software"
            )
            require(game.window.get_size() == (960, 540), "Small resolution failed")
            demo = Demo(game)
            seen = set()
            # Simulated time only. Each update uses the same input and physics as the live demo.
            for _ in range(60 * 90):
                demo.update(1 / 60)
                stage = demo.stage
                if stage not in seen:
                    seen.add(stage)
                    if stage == "results":
                        capture(game, "06-results")
                if stage == "drive" and demo.age >= 6:
                    camera = game.camera.mode
                    if camera not in seen:
                        capture(game, f"05-drive-{camera}")
                        seen.add(camera)
                if demo.done:
                    break
            require(demo.done and game.screen == "results", "Demo did not finish a real lap")
            require(game.race.completed == 1, "Demo lap was not completed")
            report["demo_lap_seconds"] = round(game.race.elapsed, 3)
            record("real time trial demo and results")
            game.screen = "menu"
            game.selected = 0
            press(game, pygame.K_RETURN)
            game.event_screen.mode = 3
            press(game, pygame.K_RETURN)
            press(game, pygame.K_RETURN)
            require(game.session.mode == "local", "Local Race did not start")
            press(game, pygame.K_ESCAPE)
            before = [car.position.copy() for car in game.session.cars]
            game.update(0.1, Input(throttle=1), Input(throttle=1))
            require(before == [car.position for car in game.session.cars], "Pause advanced cars")
            press(game, pygame.K_ESCAPE)
            for _ in range(240):
                game.update(1 / 60, Input(throttle=1), Input(throttle=1))
            capture(game, "07-local")
            record("local race and pause")
            if game.gpu:
                game.gpu.release()
                game.gpu = None
        report["passed"] = True
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        pygame.quit()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report["passed"]
