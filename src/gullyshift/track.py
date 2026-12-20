"""Closed road geometry and nearest-point queries."""

import json
import math
from dataclasses import dataclass
from pathlib import Path

from pygame import Vector2

from gullyshift.resources import resource_root


def rounded_path(points: list[Vector2]) -> list[Vector2]:
    for _ in range(3):
        result = []
        for a, b in zip(points, points[1:] + points[:1], strict=True):
            result.extend((a.lerp(b, 0.25), a.lerp(b, 0.75)))
        points = result
    return points


@dataclass
class Track:
    name: str
    seed: int
    width: float
    path: list[Vector2]

    def nearest(self, pos: Vector2) -> tuple[Vector2, Vector2, float]:
        best_dist = math.inf
        best_point = self.path[0]
        best_tangent = Vector2(1, 0)
        for a, b in zip(self.path, self.path[1:] + self.path[:1], strict=True):
            delta = b - a
            length_sq = delta.length_squared()
            if not length_sq:
                continue
            t = max(0.0, min(1.0, (pos - a).dot(delta) / length_sq))
            point = a + delta * t
            dist = pos.distance_squared_to(point)
            if dist < best_dist:
                best_dist, best_point, best_tangent = dist, point, delta.normalize()
        return best_point, best_tangent, math.sqrt(best_dist)


def load_track(path: Path | None = None) -> Track:
    data = json.loads((path or resource_root() / "data" / "canal_ring.json").read_text())
    points = [Vector2(p) for p in data["points"]]
    if len(points) < 4 or not 80 <= data["width"] <= 300:
        raise ValueError("Invalid road geometry")
    if any(a == b for a, b in zip(points, points[1:] + points[:1], strict=True)):
        raise ValueError("Road contains duplicate points")
    return Track(str(data["name"]), int(data["seed"]), float(data["width"]), rounded_path(points))


@dataclass(frozen=True)
class Gate:
    center: Vector2
    direction: Vector2
    half_width: float

    def crossed(self, previous: Vector2, current: Vector2) -> bool:
        """Count only forward crossings inside the road."""
        a = (previous - self.center).dot(self.direction)
        b = (current - self.center).dot(self.direction)
        if a > 0 or b <= 0 or b == a:
            return False
        hit = previous.lerp(current, -a / (b - a))
        return hit.distance_to(self.center) <= self.half_width


def make_gates(track: Track, count: int = 8) -> list[Gate]:
    lengths = [
        (track.path[(i + 1) % len(track.path)] - p).length() for i, p in enumerate(track.path)
    ]
    total = sum(lengths)
    if count < 3 or total <= 0:
        raise ValueError("Invalid checkpoint geometry")
    gates = []
    for number in range(count):
        target = total * number / count
        for i, length in enumerate(lengths):
            if length and target < length:
                a, b = track.path[i], track.path[(i + 1) % len(track.path)]
                gates.append(
                    Gate(a.lerp(b, target / length), (b - a).normalize(), track.width / 2 - 12)
                )
                break
            target -= length
    return gates
