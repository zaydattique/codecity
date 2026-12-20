"""Generate deterministic SI driving traces and the Phase 7 comparison plot."""

import argparse
import csv
import math
from pathlib import Path

from pygame import Vector2

from gullyshift.physics import STEP, Car, Input
from gullyshift.track import Track
from gullyshift.vehicle import METRES_PER_UNIT, VEHICLES

FIELDS = (
    "time",
    "speed_kmh",
    "heading",
    "yaw_rate",
    "slip_deg",
    "front_grip",
    "rear_grip",
    "damage",
)
DETAIL_FIELDS = (
    "front_damage",
    "rear_damage",
    "side_damage",
    "tyre_damage",
    "engine_damage",
    "steering_damage",
)


def straight():
    return Track(
        "Physics test",
        1,
        5000,
        [Vector2(0, 0), Vector2(100000, 0), Vector2(100000, 100000), Vector2(0, 100000)],
    )


def inputs(name, t):
    if name in ("scrape", "head_on"):
        return Input()
    if name == "comparison":
        steer = 0 if t < 2 else 0.65 if t < 3.5 else -0.45 if t < 4.5 else 0
        return Input(throttle=0.8, steer=steer, handbrake=2.5 <= t < 2.8)
    if name == "acceleration":
        return Input(throttle=1)
    if name == "braking":
        return Input(brake=True)
    if name == "circle":
        return Input(throttle=0.35, steer=0.25)
    if name in ("left", "right"):
        return Input(throttle=0.4, steer=(0.5 if name == "left" else -0.5))
    if name == "release":
        steer = 0.55 if 0.4 < t < 1.3 else -0.3 if 1.3 <= t < 2 else 0
        return Input(throttle=0.4, steer=steer, handbrake=0.65 <= t < 0.95)
    raise ValueError(name)


def trace(name, vehicle="raat", wet=False):
    track = straight()
    if name in ("scrape", "head_on"):
        track.width = 160
    speed = 0 if name in ("comparison", "acceleration") else 100 / (3.6 * METRES_PER_UNIT)
    car = Car(Vector2(1000, 0), 0, Vector2(speed, 0), vehicle=VEHICLES[vehicle])
    if name == "scrape":
        car.position.y, car.velocity = 66, Vector2(100, 25)
    elif name == "head_on":
        car.position.y, car.velocity = 60, Vector2(0, 200)
        car.heading = math.pi / 2
    rows = []
    for i in range(720):
        t = i * STEP
        car.step(inputs(name, t), track, STEP, wet)
        if i % 4 == 0:
            rows.append(
                (
                    t,
                    car.velocity.length() * METRES_PER_UNIT * 3.6,
                    car.heading,
                    car.yaw_rate,
                    math.degrees(car.slip_angle),
                    car.front_grip,
                    car.rear_grip,
                    100 - car.damage.condition,
                    car.damage.front,
                    car.damage.rear,
                    car.damage.left + car.damage.right,
                    car.damage.tyres,
                    car.damage.engine,
                    car.damage.steering,
                )
            )
    return rows


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(
            [[round(n, 5) if isinstance(n, float) else n for n in row] for row in rows]
        )


def plot(path, baseline, after):
    width, height = 900, 730
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#131618"/>',
        '<g font-family="sans-serif" font-size="14" fill="#f4edde">',
        '<text x="48" y="30" font-size="20">Driving trace comparison</text>',
        '<text x="550" y="30" fill="#a4a6a1">Grey: baseline</text>',
        '<text x="720" y="30" fill="#f56425">Orange: Phase 7</text>',
    ]
    for panel, (column, label, lo, hi) in enumerate(
        (
            (1, "Speed (km/h, SI conversion)", 0, 300),
            (3, "Yaw rate (rad/s)", -4, 4),
            (4, "Body slip (degrees)", -100, 100),
            (6, "Rear lateral capacity fraction", 0, 1),
        )
    ):
        top = 65 + panel * 164
        left, right, bottom = 80, 866, top + 120
        svg.append(f'<text x="48" y="{top - 8}">{label}</text>')
        for tick in range(3):
            y = top + tick * 60
            val = hi - (hi - lo) * tick / 2
            svg.append(f'<path d="M{left} {y}H{right}" stroke="#393d3f" fill="none"/>')
            svg.append(f'<text x="70" y="{y + 4}" text-anchor="end">{val:g}</text>')
        for rows, color in ((baseline, "#929995"), (after, "#f56425")):
            points = " ".join(
                f"{left + row[0] / 6 * (right - left):.1f},"
                f"{bottom - (row[column] - lo) / (hi - lo) * 120:.1f}"
                for row in rows
            )
            svg.append(
                f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>'
            )
        for sec in range(7):
            x = left + sec / 6 * (right - left)
            svg.append(f'<text x="{x:.1f}" y="{bottom + 17}" text-anchor="middle">{sec}s</text>')
    svg.append("</g></svg>")
    path.write_text("\n".join(svg), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("docs/physics"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    after = trace("comparison")
    write_csv(args.output / "after.csv", (*FIELDS, *DETAIL_FIELDS), after)
    rows = []
    for vehicle in VEHICLES:
        for wet in (False, True):
            for name in (
                "acceleration",
                "braking",
                "circle",
                "left",
                "right",
                "release",
                "scrape",
                "head_on",
            ):
                rows.extend((vehicle, int(wet), name, *row) for row in trace(name, vehicle, wet))
    write_csv(
        args.output / "traces.csv", ("vehicle", "wet", "scenario", *FIELDS, *DETAIL_FIELDS), rows
    )
    with (args.output / "baseline.csv").open(encoding="utf-8") as stream:
        baseline = [tuple(float(row[k]) for k in FIELDS) for row in csv.DictReader(stream)]
    plot(args.output / "comparison.svg", baseline, after)


if __name__ == "__main__":
    main()
