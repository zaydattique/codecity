"""Real GL output and matching PCM on the simulation clock. ffmpeg is QA-only."""

import argparse
import csv
import math
import subprocess
import tempfile
from pathlib import Path

import pygame
from verify_upgrade import Settings, check, game_for, start

from gullyshift.config import HIGH
from gullyshift.garage import Build
from gullyshift.physics import Input
from gullyshift.session import Driver

FPS = 24


def film(g, out, folder, demo, stride=1):
    raw = folder / "mix.s16"
    silent = folder / "video.mp4"
    encoder = subprocess.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "960x540",
            "-r",
            str(FPS // stride),
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            str(silent),
        ],
        stdin=subprocess.PIPE,
    )
    distance = 0.0
    frame = 0

    def advance(ctrl=None):
        ctrl = ctrl or Input()
        nonlocal distance, frame
        before = g.car.position.copy()
        g.update(1 / FPS, ctrl)
        if frame % stride == 0:
            g.draw(capture=True)
            check(g, "opengl")
            encoder.stdin.write(pygame.image.tobytes(g.capture_surface(), "RGB"))
        car = g.car
        distance += car.position.distance_to(before) * 0.1
        trace.writerow(
            (
                frame,
                round(frame / FPS, 4),
                g.screen,
                g.track.id,
                round(distance, 4),
                car.speed_kmh,
                round(car.rpm),
                car.gear,
                round(ctrl.throttle, 4),
                int(ctrl.handbrake),
                int(ctrl.brake),
                round(math.degrees(car.steer_angle), 3),
                round(math.degrees(car.slip_angle), 3),
                int(car.sliding),
                round(100 - car.damage.condition, 3),
                g.race.dnf,
            )
        )
        if frame % 120 == 0:
            print(frame, g.screen, round(distance, 1), flush=True)
        frame += 1

    try:
        with raw.open("wb") as stream, out.with_suffix(".csv").open("w", newline="") as handle:
            trace = csv.writer(handle)
            trace.writerow(
                "frame seconds screen circuit distance_m km_h rpm gear throttle handbrake "
                "brake steering_deg slip_deg sliding damage dnf".split()
            )
            g.audio.capture = stream.write
            if demo == "cities":
                cities(g, advance)
            elif demo in ("recovery", "scrape"):
                driver = start(g, "canal_ring")
                sliding_frames = 0
                for i in range((8 if demo == "scrape" else 12) * FPS):
                    t = i / FPS
                    ctrl = driver.drive_input(g.track, [], 1 / FPS)
                    if t < 3.25:
                        ctrl = Input(throttle=1, nitro=True)
                    elif t < 3.65:
                        ctrl = Input(
                            throttle=0.65, steer=-0.47 if demo == "scrape" else 0.47, handbrake=True
                        )
                    advance(ctrl)
                    if t >= 3.65 and g.car.sliding:
                        sliding_frames += 1
                if demo == "scrape":
                    if not g.car.damage.scratches or g.race.dnf:
                        raise RuntimeError("Expected live side contact")
                elif g.car.damage.condition < 100 or sliding_frames < FPS or g.car.sliding:
                    raise RuntimeError("Expected clean slide and recovery")
            elif demo:
                tour(g, advance)
            else:
                driver = start(g, "canal_ring")
                g.rewards_enabled = True
                for i in range(86 * FPS):
                    t = i / FPS
                    ctrl = driver.drive_input(g.track, [], 1 / FPS)
                    if t < 3.25:
                        ctrl = Input(throttle=1, nitro=True)
                    elif t < 3.65:
                        ctrl = Input(throttle=0.65, steer=-0.47, handbrake=True)
                    advance(ctrl)
                    if g.screen == "results":
                        break
                if not g.race.finished or g.race.dnf or not g.receipt:
                    raise RuntimeError("No finish")
                for _ in range(3 * FPS):
                    advance()
    finally:
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("video encoder")
    if abs(raw.stat().st_size // 2 - frame * g.audio.rate / FPS) > 1:
        raise RuntimeError("PCM clock drift")
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(silent),
            "-f",
            "s16le",
            "-ar",
            str(g.audio.rate),
            "-ac",
            "1",
            "-i",
            str(raw),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "96k",
            "-movflags",
            "+faststart",
            str(out),
        ],
        check=True,
    )


def cities(g, advance):
    for name, model in (
        ("karachi_seafront", "mark_ii"),
        ("islamabad_margalla", "raat"),
        ("murree_hill", "safar"),
    ):
        g.profile.builds[model] = Build()
        g.profile.active = model
        g.settings.lighting = int(name == "karachi_seafront")
        g.settings.rain = bool(g.settings.lighting)
        driver = start(g, name)
        for i in range(8 * FPS):
            ctrl = driver.drive_input(g.track, [], 1 / FPS)
            if name == "murree_hill":
                ctrl = Input(throttle=1, nitro=True, steer=0.8 if i > 96 else 0)
            elif i < 50:
                ctrl = Input(throttle=1)
            advance(ctrl)
    if not g.race.dnf:
        raise RuntimeError("Expected a severe impact")
    for _ in range(28):
        advance()
    g.activate()
    if g.car.damage.totaled:
        raise RuntimeError("Restart failed")
    for _ in range(4 * FPS):
        advance(Input(throttle=1))


def tour(g, advance):
    for _ in range(42):
        advance()
    for spec in g.catalog:
        g.profile.builds[spec.id] = Build()
        g.profile.active = spec.id
        g.screen = "menu"
        g.selected = 1
        g.activate()
        g.garage.angle = 0.52
        for _ in range(36):
            advance()
    g.screen = "menu"
    g.selected = 4
    g.activate()
    studio = g.studio
    for _ in range(20):
        advance()
    studio.choose_theme()
    studio.choice = 1
    for _ in range(30):
        advance()
    studio.apply_theme()
    studio.starter()
    for _ in range(38):
        advance()
    studio.action("Validate")
    for _ in range(24):
        advance()
    studio.action("Save")
    studio.text = "Coastal Run"
    for _ in range(24):
        advance()
    studio.submit()
    g.studio_result(studio.action("Test Drive"))
    driver = Driver(g.car, 0, 124)
    for _ in range(190):
        advance(driver.drive_input(g.track, [], 1 / FPS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--recovery", action="store_true")
    modes.add_argument("--demo", action="store_true")
    modes.add_argument("--scrape", action="store_true")
    modes.add_argument("--cities", action="store_true")
    parser.add_argument("--stride", choices=(1, 2, 3), type=int, default=1)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        game = game_for(Path(tmp) / "settings.json", "opengl", Settings(1, HIGH, 83))
        film(
            game,
            args.out,
            Path(tmp),
            "scrape"
            if args.scrape
            else "recovery"
            if args.recovery
            else "cities"
            if args.cities
            else args.demo,
            args.stride,
        )
        game.gpu.release()
        pygame.quit()
