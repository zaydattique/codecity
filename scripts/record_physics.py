"""Record 30 seconds of actual game rendering for the Phase 7 checkpoint.

Requires ffmpeg with libx264. The three segments are independent test starts.
"""

import argparse
import json
import math
import os
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("docs/physics/phase7-driving.mp4"))
    args = parser.parse_args()
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    import pygame

    from gullyshift.app import Game
    from gullyshift.config import Settings
    from gullyshift.session import Driver
    from gullyshift.vehicle import METRES_PER_UNIT

    args.output.parent.mkdir(parents=True, exist_ok=True)
    command = [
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
        "30",
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "25",
        "-pix_fmt",
        "yuv420p",
        str(args.output.resolve()),
    ]
    segments = []
    with tempfile.TemporaryDirectory(prefix="gullyshift-record-") as directory:
        pygame.display.init()
        pygame.font.init()
        game = Game(Settings(resolution=1, quality=0, volume=0), Path(directory) / "settings.json")
        game.event_mode = 2
        game.event_track = next(
            i for i, track in enumerate(game.tracks) if track.id == "ring_express"
        )
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
        try:
            for speed in (60, 100, 140):
                game.start()
                # Select the straightest 400-unit stretch of the actual circuit.
                track = game.track
                start = min(
                    range(0, int(track.length), 10),
                    key=lambda d: sum(
                        abs(math.atan2(a.x * b.y - a.y * b.x, a.dot(b)))
                        for a, b in zip(
                            [track.sample(d + k)[1] for k in (0, 100, 200, 300)],
                            [track.sample(d + k)[1] for k in (100, 200, 300, 400)],
                            strict=True,
                        )
                    ),
                )
                position, tangent = track.sample(start)
                game.car.position = position
                game.car.heading = math.atan2(tangent.y, tangent.x)
                game.car.velocity = tangent * (speed / (3.6 * METRES_PER_UNIT))
                game.race.countdown = 0
                game.camera.center = game.street.point(position)
                game.camera.heading = game.car.heading
                game.camera.mode = 1
                driver = Driver(game.car, 0, speed / (3.6 * METRES_PER_UNIT))
                speeds, slides, released_slides = [], 0, 0
                for frame in range(300):
                    control = driver.drive_input(track, [], 1 / 30)
                    if 3 <= frame < 35:
                        steer = 0.55 if frame < 20 else -0.15
                        control = replace(control, steer=steer, handbrake=6 <= frame < 15)
                    game.update(1 / 30, control)
                    if game.screen != "drive":
                        raise RuntimeError(f"{speed} km/h segment ended early")
                    game.draw()
                    encoder.stdin.write(pygame.image.tobytes(game.window, "RGB"))
                    speeds.append(game.car.speed_kmh)
                    slides += int(game.car.sliding)
                    released_slides += int(15 <= frame < 45 and game.car.sliding)
                segments.append(
                    {
                        "entry_kmh": speed,
                        "min_kmh": min(speeds),
                        "max_kmh": max(speeds),
                        "sliding_frames": slides,
                        "post_release_sliding_frames": released_slides,
                        "totaled": game.car.damage.totaled,
                    }
                )
        finally:
            encoder.stdin.close()
            code = encoder.wait()
            pygame.quit()
        if code:
            raise RuntimeError(f"ffmpeg exited with {code}")
    args.output.with_suffix(".json").write_text(json.dumps(segments, indent=2) + "\n")
    print(json.dumps(segments, indent=2))


if __name__ == "__main__":
    main()
