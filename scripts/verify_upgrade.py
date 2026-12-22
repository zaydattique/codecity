"""Native OpenGL candidate validation and explicit moving gameplay captures.

Use a real SDL window for laptop measurements, or SDL_VIDEODRIVER=offscreen
to exercise OpenGL via a headless Linux adapter. Never measure capture readbacks
as gameplay frame time. The silent recording is frame-for-frame simulated time.
"""

import argparse
import json
import math
import os
import platform
import statistics
import subprocess
import tempfile
import time
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from gullyshift.app import Game
from gullyshift.config import Settings
from gullyshift.garage import Build
from gullyshift.physics import STEP, Input
from gullyshift.render import Camera
from gullyshift.session import Driver
from gullyshift.vehicle import METRES_PER_UNIT


def check(game, backend):
    if backend == "opengl" and not game.gpu:
        raise RuntimeError(f"OpenGL fell back: {game.renderer_warning}")


def game_for(path, backend, settings):
    os.environ["GULLYSHIFT_RENDERER"] = backend
    pygame.display.quit()
    pygame.display.init()
    pygame.font.init()
    game = Game(settings, path)
    check(game, backend)
    # Isolated visual QA unlock, never written to normal profiles/economy.
    game.profile.builds["safar"] = Build()
    game.profile.active = "safar"
    game.rewards_enabled = False
    return game


def capture(game, path):
    game.draw(capture=True)
    if os.environ["GULLYSHIFT_RENDERER"] == "opengl":
        check(game, "opengl")
    pygame.image.save(game.capture_surface(), str(path))


def start(game, track_id, mode=2):
    game.event_track = next(i for i, t in enumerate(game.tracks) if t.id == track_id)
    game.event_mode = mode
    game.test_track = None
    game.start()
    game.race.countdown = 0
    return Driver(game.car, 0, 145)


def step(game, driver, dt=1 / 60, controls=None):
    if game.screen != "drive":
        return
    game.update(dt, controls or driver.drive_input(game.track, game.session.vehicles, STEP))


def stats(times):
    return {
        "fps": round(1 / statistics.mean(times), 2),
        "p95_ms": round(sorted(times)[round((len(times) - 1) * 0.95)] * 1000, 3),
        "median_ms": round(statistics.median(times) * 1000, 3),
    }


def measure(path, output, frames):
    rows = []
    for backend in ("software", "opengl"):
        for resolution, quality, mode, lighting, rain in (
            (0, 1, 0, 0, False),
            (0, 0, 0, 1, True),
            (1, 0, 3, 1, True),
        ):
            game = game_for(path, backend, Settings(resolution, quality, 0, lighting, rain))
            driver = start(game, "canal_ring", mode)
            second = Driver(game.session.cars[1], 25, 125) if mode == 3 else None
            update, draw, total = [], [], []
            for i in range(60 + frames):
                if game.screen != "drive":
                    driver = start(game, "canal_ring", mode)
                    second = Driver(game.session.cars[1], 25, 125) if mode == 3 else None
                t = time.perf_counter()
                control = driver.drive_input(
                    game.track, [] if second else game.session.vehicles, STEP
                )
                ctrl2 = second.drive_input(game.track, [], STEP) if second else None
                game.update(1 / 60, control, ctrl2)
                m = time.perf_counter()
                game.draw()
                end = time.perf_counter()
                check(game, backend)
                if i >= 60:
                    update.append(m - t)
                    draw.append(end - m)
                    total.append(end - t)
            row = {
                "backend": backend,
                "adapter": game.gpu.ctx.info["GL_RENDERER"] if game.gpu else "SDL software",
                "resolution": list(game.window.get_size()),
                "quality": quality,
                "mode": "local" if mode == 3 else "circuit",
                "weather": "night rain" if rain else "day dry",
                "frames": frames,
                **stats(total),
                "update_median_ms": round(statistics.median(update) * 1000, 3),
                "draw_median_ms": round(statistics.median(draw) * 1000, 3),
            }
            rows.append(row)
            print(json.dumps(row), flush=True)
            if game.gpu:
                game.gpu.release()
            pygame.display.quit()
    report = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu": next(
            (
                line.split(":", 1)[1].strip()
                for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")
            ),
            platform.processor(),
        )
        if Path("/proc/cpuinfo").exists()
        else platform.processor(),
        "video_driver": os.environ.get("SDL_VIDEODRIVER", "native default"),
        "conditions": "60 warmup, uncapped real update and draw including swap, no capture",
        "results": rows,
    }
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def capture_all(path, out):
    out.mkdir(parents=True, exist_ok=True)
    encoder = subprocess.Popen(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            "960x540",
            "-framerate",
            "24",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "fast",
            "-crf",
            "24",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out / "gullyshift-gameplay.mp4"),
        ],
        stdin=subprocess.PIPE,
    )
    trace = []

    def record(game):
        game.draw(capture=True)
        if os.environ["GULLYSHIFT_RENDERER"] == "opengl":
            check(game, "opengl")
        surface = game.capture_surface()
        if surface.get_size() != (960, 540):
            surface = pygame.transform.smoothscale(surface, (960, 540))
        encoder.stdin.write(pygame.image.tobytes(surface, "RGB"))

    def clip(game, driver, name, frames, modifier=None):
        slides, post_release = 0, 0
        speeds = []
        for frame in range(frames):
            if game.screen == "drive":
                ctrl = driver.drive_input(game.track, game.session.vehicles, STEP)
                if modifier:
                    ctrl = modifier(frame, ctrl)
                step(game, driver, 1 / 24, ctrl)
            record(game)
            speeds.append(game.car.speed_kmh)
            slides += int(game.car.sliding)
            post_release += int(frame >= 18 and game.car.sliding)
        trace.append(
            {
                "clip": name,
                "frames": frames,
                "speed_min": min(speeds),
                "speed_max": max(speeds),
                "sliding_frames": slides,
                "post_18_sliding_frames": post_release,
                "condition": game.car.damage.condition,
                "dnf": game.race.dnf,
            }
        )

    try:
        # Matched real motion with both backends. Same state and controller, no fake speed.
        for backend in ("software", "opengl"):
            g = game_for(path, backend, Settings(1, 1, 0))
            driver = start(g, "canal_ring")
            for _ in range(180):
                step(g, driver)
            capture(g, out / f"lahore-{backend}-matched.png")
            clip(g, driver, f"lahore-{backend}", 72)
            if g.gpu:
                g.gpu.release()
        g = game_for(path, "opengl", Settings(1, 1, 0))
        for city in ("canal_ring", "karachi_seafront", "islamabad_margalla", "murree_hill"):
            for night in (False, True):
                g.settings.lighting = int(night)
                g.settings.rain = night
                driver = start(g, city)
                for _ in range(150):
                    step(g, driver)
                capture(g, out / f"{city}-{'night-rain' if night else 'day'}.png")
                if (city == "karachi_seafront" and night) or (
                    city in ("islamabad_margalla", "murree_hill") and not night
                ):
                    clip(g, driver, city + ("-wet" if night else "-dry"), 60)
        # Explicit tested entry condition, then physics-driven drift and recovery.
        g.settings.lighting = 0
        g.settings.rain = False
        driver = start(g, "ring_express")
        track = g.track
        distance = min(
            range(0, int(track.length), 20),
            key=lambda d: sum(
                abs(math.atan2(a.cross(b), a.dot(b)))
                for a, b in zip(
                    [track.sample(d + k)[1] for k in (0, 100, 200)],
                    [track.sample(d + k)[1] for k in (100, 200, 300)],
                    strict=True,
                )
            ),
        )
        pos, tangent = track.sample(distance)
        g.car.position = pos
        g.car.heading = math.atan2(tangent.y, tangent.x)
        g.car.velocity = tangent * (100 / (3.6 * METRES_PER_UNIT))
        g.camera = Camera(g.street, g.car)

        def drift(frame, ctrl):
            if frame < 30:
                return replace(ctrl, steer=0.55 if frame < 14 else -0.15, handbrake=4 <= frame < 12)
            return ctrl

        clip(g, driver, "handbrake-release", 100, drift)
        capture(g, out / "post-drift.png")
        # Two real boundary contacts with explicitly prepared entry conditions.
        for normal_speed in (35, 200):
            driver = start(g, "ring_express")
            p, f = g.track.sample(300)
            side = pygame.Vector2(-f.y, f.x)
            g.car.position = p + side * (g.track.width / 2 - 14)
            g.car.heading = (
                math.atan2(f.y, f.x) if normal_speed < 100 else math.atan2(side.y, side.x)
            )
            g.car.velocity = f * 80 + side * normal_speed
            g.camera = Camera(g.street, g.car)
            clip(
                g,
                driver,
                "scrape" if normal_speed < 100 else "major-impact",
                36,
                lambda frame, ctrl: Input(),
            )
            capture(g, out / ("scrape.png" if normal_speed < 100 else "dnf.png"))
        # Real four-angle garage and actual driving for six models.
        for spec in g.catalog:
            g.profile.builds[spec.id] = Build()
            g.profile.active = spec.id
            g.screen = "menu"
            g.selected = 1
            g.activate()
            for angle, name in (
                (math.pi, "front"),
                (0, "rear"),
                (math.pi / 2, "side"),
                (0.65, "three-quarter"),
            ):
                g.garage.angle = angle
                capture(g, out / f"{spec.id}-garage-{name}.png")
            driver = start(g, "canal_ring")
            for _ in range(90):
                step(g, driver)
            capture(g, out / f"{spec.id}-driving.png")
        g.screen = "menu"
        g.selected = 4
        g.activate()
        studio = g.studio
        studio.choose_theme()
        studio.choice = 1
        studio.apply_theme()
        studio.starter()
        capture(g, out / "studio-edit.png")
        studio.action("Save")
        studio.text = "Seafront Practice"
        studio.submit()
        g.studio_result(studio.action("Test Drive"))
        g.race.countdown = 0
        driver = Driver(g.car, 0, 75)
        for _ in range(120):
            step(g, driver)
        capture(g, out / "studio-test-drive.png")
        clip(g, driver, "studio-test-drive", 48)
        g.test_track = None
        g.refresh_tracks()
        assert any(t.id == studio.doc["id"] for t in g.tracks)
        driver = start(g, "canal_ring", 3)
        capture(g, out / "split-screen.png")
        g.gpu.release()
    finally:
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("FFmpeg encoding failed")
        pygame.quit()
    (out / "capture-trace.json").write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(trace), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--measure", type=Path)
    parser.add_argument("--capture", type=Path)
    args = parser.parse_args()
    if not args.measure and not args.capture:
        parser.error("Provide --measure or --capture")
    if args.frames < 30:
        parser.error("At least 30 measured frames")
    with tempfile.TemporaryDirectory(prefix="gully-upgrade-") as tmp:
        path = Path(tmp) / "settings.json"
        if args.measure:
            measure(path, args.measure, args.frames)
        if args.capture:
            capture_all(path, args.capture)


if __name__ == "__main__":
    main()
