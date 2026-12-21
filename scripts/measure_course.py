"""Measure a single-lap Canal Ring practice run using the driving simulation."""

import argparse
import json
from pathlib import Path

from gullyshift.garage import Appearance
from gullyshift.physics import STEP, Car
from gullyshift.race import Race
from gullyshift.session import Driver
from gullyshift.track import load_track
from gullyshift.vehicle import VEHICLES


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    track = load_track()
    car = Car.at_start(track, appearance=Appearance(body=2), vehicle=VEHICLES["safar"])
    driver = Driver(car, 0, 175)
    race = Race(track, target_laps=1)
    race.countdown = 0
    for _ in range(round(150 / STEP)):
        old = car.position.copy()
        car.step(driver.drive_input(track, [], STEP), track, STEP)
        race.step(old, car, STEP)
        if race.finished:
            break
    report = {
        "track": track.name,
        "length_metres": round(track.length * 0.1, 2),
        "conditions": "Dry, solo, stability on, scripted driver, target 63 km/h, 120 Hz",
        "completed": race.finished and not race.dnf and race.completed == 1,
        "elapsed_seconds": round(race.elapsed, 3),
        "lap_seconds": [round(t, 3) for t in race.lap_times],
        "body_condition": round(car.damage.condition, 2),
    }
    result = json.dumps(report, indent=2)
    print(result)
    if args.output:
        args.output.write_text(result + "\n", encoding="utf-8")
    if not report["completed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
