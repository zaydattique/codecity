"""Measure each roster car with identical fixed-step inputs on a straight."""

import argparse
import json
import math
from pathlib import Path

from physics_trace import straight

from gullyshift.garage import Build, load_catalog
from gullyshift.physics import STEP, Car, Input
from gullyshift.vehicle import METRES_PER_UNIT, VEHICLES


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    track = straight()
    rows = []
    for spec in load_catalog():

        def fresh(speed=0, spec=spec):
            from pygame import Vector2

            return Car(
                Vector2(1000, 0),
                0,
                Vector2(speed / 0.36, 0),
                tune=Build().tune(spec),
                vehicle=VEHICLES[spec.id],
            )

        car = fresh()
        times = {}
        for frame in range(round(45 / STEP)):
            car.step(Input(throttle=1), track)
            for speed in (60, 100):
                if car.speed_kmh >= speed and str(speed) not in times:
                    times[str(speed)] = round((frame + 1) * STEP, 3)
        brake = fresh(60)
        start = brake.position.x
        for _ in range(round(10 / STEP)):
            brake.step(Input(brake=True), track)
            if brake.speed_kmh < 1:
                break
        turn = fresh(60)
        for frame in range(round(1 / STEP)):
            turn.step(Input(throttle=0.5, steer=0.22, handbrake=0.2 < frame * STEP < 0.3), track)
        rows.append(
            {
                "id": spec.id,
                "drive": car.vehicle.drive,
                "seconds_to_kmh": times,
                "speed_after_45s_kmh": car.speed_kmh,
                "braking_60_to_1_metres": round(abs(brake.position.x - start) * METRES_PER_UNIT, 2),
                "slip_after_1s_degrees": round(math.degrees(turn.slip_angle), 2),
            }
        )
    report = {
        "conditions": "Dry straight, stock builds, 120 Hz, assist off, identical input",
        "cars": rows,
    }
    data = json.dumps(report, indent=2)
    print(data)
    if args.output:
        args.output.write_text(data + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
