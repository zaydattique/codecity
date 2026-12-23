"""Timed live classroom check. Runs installed game with isolated saves and active audio."""

import argparse
import json
import os
import platform
import statistics
import tempfile
import time
from pathlib import Path

import pygame

from gullyshift.app import Game
from gullyshift.config import HIGH, Settings
from gullyshift.session import Driver


def run(folder, seconds, full_hd=False):
    report = {"platform": platform.platform(), "python": platform.python_version(), "runs": []}
    scenarios = [
        ("canal_ring", HIGH, False, False, 0),
        ("karachi_seafront", HIGH, False, True, 0),
        ("murree_hill", HIGH, True, True, 0),
        ("islamabad_margalla", HIGH, True, False, 1),
    ]
    if full_hd:
        scenarios.append(("canal_ring", HIGH, False, False, 2))
    for city, quality, local, wet, res in scenarios:
        pygame.display.init()
        pygame.font.init()
        game = Game(
            Settings(res if res < 2 else 0, quality, 65, int(wet), wet), folder / "settings.json"
        )
        if res == 2:
            game.open_display((1920, 1080))
            if pygame.display.get_window_size() != (1920, 1080):
                raise RuntimeError("1080p window could not be created")
        game.rewards_enabled = False
        game.event_track = next(i for i, t in enumerate(game.tracks) if t.id == city)
        game.event_mode = 3 if local else 0
        samples = []
        started = previous = None
        try:

            def restart(game=game, local=local):
                game.start()
                game.race.countdown = 0
                if local:
                    game.session.races[1].countdown = 0
                return [
                    Driver(car, i * 24, 145 - i * 15)
                    for i, car in enumerate(game.session.cars if local else (game.car,))
                ]

            pilots = restart()
            begin = time.perf_counter()
            previous = begin
            while True:
                now = time.perf_counter()
                for event in pygame.event.get():
                    if event.type == pygame.QUIT or (
                        event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
                    ):
                        report["cancelled"] = True
                        return report
                step = now - previous
                previous = now
                if game.screen == "results":
                    pilots = restart()
                controls = [
                    d.drive_input(game.track, [] if local else game.session.vehicles, step)
                    for d in pilots
                ]
                game.update(step, *controls)
                game.draw()
                end = time.perf_counter()
                if started:
                    samples.append(end - now)
                    if end - started >= seconds:
                        break
                elif end - begin >= 3:
                    started = end
            report["runs"].append(
                {
                    **game.asset_identity,
                    "scene": game.gpu.target.size,
                    "track": city,
                    "local": local,
                    "quality": "High",
                    "weather": "night rain" if wet else "day dry",
                    "size": game.window.get_size(),
                    "audio": game.audio.available,
                    "driver": pygame.display.get_driver(),
                    "renderer": game.gpu.ctx.info["GL_RENDERER"],
                    "frames": len(samples),
                    "elapsed": round(end - started, 2),
                    "fps": round(1 / statistics.mean(samples), 2),
                    "p95_ms": round(sorted(samples)[round(0.95 * (len(samples) - 1))] * 1000, 3),
                }
            )
        finally:
            if game.gpu:
                game.gpu.release()
            pygame.quit()
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=150, help="Measured seconds per scenario")
    parser.add_argument("--out", type=Path, default=Path("laptop.json"))
    parser.add_argument("--full-hd", action="store_true", help="Include a fifth 1920x1080 run")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 1800:
        parser.error("Choose 1 to 1800 seconds per scenario")
    if os.environ.get("SDL_VIDEODRIVER") in ("dummy", "offscreen"):
        print("Offscreen run. No physical display verification.")
    with tempfile.TemporaryDirectory() as tmp:
        results = run(Path(tmp), args.seconds, args.full_hd)
    args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(args.out)
