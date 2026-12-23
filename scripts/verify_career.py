"""Exercise a clean local career through real time trials and a garage purchase."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from gullyshift.app import Game
from gullyshift.config import Settings
from gullyshift.garage import load_profile
from gullyshift.session import Driver


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture-dir", type=Path)
    parser.add_argument("--record", type=Path, help="Record final drive and results with ffmpeg")
    args = parser.parse_args()
    recorder = None
    if args.record:
        args.record.parent.mkdir(parents=True, exist_ok=True)
        recorder = subprocess.Popen(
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
                "640x360",
                "-r",
                "12",
                "-i",
                "-",
                "-an",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "25",
                "-movflags",
                "+faststart",
                str(args.record),
            ],
            stdin=subprocess.PIPE,
        )

    def still(name):
        if args.capture_dir:
            args.capture_dir.mkdir(parents=True, exist_ok=True)
            game.draw(capture=True)
            pygame.image.save(game.capture_surface(), str(args.capture_dir / f"{name}.png"))

    def frame(repeat=1):
        if recorder:
            game.draw(capture=True)
            surface = pygame.transform.smoothscale(game.capture_surface(), (640, 360))
            data = pygame.image.tobytes(surface, "RGB")
            for _ in range(repeat):
                recorder.stdin.write(data)

    pygame.display.init()
    pygame.font.init()
    with tempfile.TemporaryDirectory(prefix="gullyshift-career-") as directory:
        settings = Path(directory) / "settings.json"
        game = Game(Settings(volume=0), settings)
        results = []
        for track_id in ("canal_ring", "karachi_seafront", "islamabad_margalla", "murree_hill"):
            game.event_track = next(
                i for i, track in enumerate(game.tracks) if track.id == track_id
            )
            game.event_mode = 2
            game.start()
            game.race.countdown = 0
            driver = Driver(game.car, 0, 140)
            for tick in range(60 * 240):
                controls = driver.drive_input(game.track, [], 1 / 60)
                game.update(1 / 60, controls)
                if (
                    track_id == "murree_hill"
                    and game.race.elapsed > 84
                    and tick % 5 == 0
                    and game.screen == "drive"
                ):
                    frame()
                if game.screen == "results":
                    break
            if game.screen != "results" or game.race.dnf or not game.receipt:
                raise RuntimeError(f"Time trial failed: {track_id}")
            if track_id == "murree_hill":
                frame(42)
            results.append(
                {
                    "track": track_id,
                    "seconds": round(game.race.elapsed, 2),
                    "earned": game.reward,
                    "wallet": game.profile.credits,
                }
            )
            still(f"{track_id}-results")
        game.screen, game.selected = "menu", 1
        game.activate()
        game.garage.index = 3
        game.garage.focus = 0
        still("before-purchase")
        frame(24)
        game.garage.commit()
        game.profile = game.garage.profile
        still("after-purchase")
        frame(36)
        restored = load_profile(game.garage_path, game.catalog)
        if restored.active != "raat" or "raat" not in restored.builds:
            raise RuntimeError("KE70 purchase failed")
        game.gpu.release()
        pygame.display.quit()
        pygame.display.init()
        game = Game(Settings(volume=0), settings)
        if game.profile != restored:
            raise RuntimeError("Career did not survive restart")
        print(
            json.dumps(
                {
                    "events": results,
                    "equipped": restored.active,
                    "wallet_after_purchase": restored.credits,
                },
                indent=2,
            )
        )
    pygame.quit()
    if recorder:
        recorder.stdin.close()
        if recorder.wait() != 0:
            raise RuntimeError("Video recording failed")


if __name__ == "__main__":
    main()
