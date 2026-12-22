"""Closed road geometry and nearest-point queries."""

import json
import math
from dataclasses import dataclass, field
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
    id: str = "canal_ring"
    distances: list[float] = field(init=False)
    length: float = field(init=False)
    gate_indices: list[int] | None = None
    scenery: list[dict] | None = None
    theme: str | None = None

    def __post_init__(self):
        self.distances = [0.0]
        for i, point in enumerate(self.path):
            self.distances.append(
                self.distances[-1] + point.distance_to(self.path[(i + 1) % len(self.path)])
            )
        self.length = self.distances[-1]
        # Index segments by a padded bounding box. Queries beyond the padding
        # fall back to the full scan, preserving exact nearest-point results.
        self._segments = []
        self._near_grid = {}
        for i, a in enumerate(self.path):
            b = self.path[(i + 1) % len(self.path)]
            delta = b - a
            length_sq = delta.length_squared()
            if not length_sq:
                continue
            segment = (a, delta, 1 / length_sq, delta.normalize())
            index = len(self._segments)
            self._segments.append(segment)
            for x in range(
                math.floor((min(a.x, b.x) - 160) / 100), math.floor((max(a.x, b.x) + 160) / 100) + 1
            ):
                for y in range(
                    math.floor((min(a.y, b.y) - 160) / 100),
                    math.floor((max(a.y, b.y) + 160) / 100) + 1,
                ):
                    self._near_grid.setdefault((x, y), []).append(index)

    def sample(self, distance: float) -> tuple[Vector2, Vector2]:
        from bisect import bisect_right

        distance %= self.length
        i = min(len(self.path) - 1, bisect_right(self.distances, distance) - 1)
        a, b = self.path[i], self.path[(i + 1) % len(self.path)]
        delta = b - a
        return a + delta * ((distance - self.distances[i]) / delta.length()), delta.normalize()

    def grid_slots(self):
        for distance, lane in ((-45, -25), (-77, 25), (-109, -25)):
            pos, tangent = self.sample(distance)
            side = Vector2(-tangent.y, tangent.x)
            yield pos + side * lane, tangent

    def progress(self, pos: Vector2, near: float | None = None, window: float = 140) -> float:
        best, along = math.inf, 0.0
        for i, a in enumerate(self.path):
            delta = self.path[(i + 1) % len(self.path)] - a
            length_sq = delta.length_squared()
            if not length_sq:
                continue
            t = max(0, min(1, (pos - a).dot(delta) / length_sq))
            candidate = self.distances[i] + math.sqrt(length_sq) * t
            if near is not None:
                offset = (candidate - near + self.length / 2) % self.length - self.length / 2
                if abs(offset) > window:
                    continue
            distance = pos.distance_squared_to(a + delta * t)
            if distance < best:
                best, along = distance, candidate
        return self.progress(pos) if best == math.inf and near is not None else along

    def nearest(self, pos: Vector2) -> tuple[Vector2, Vector2, float]:
        def scan(indices):
            best_dist = math.inf
            best_point = self.path[0]
            best_tangent = Vector2(1, 0)
            for index in indices:
                a, delta, inverse_sq, tangent = self._segments[index]
                t = max(0.0, min(1.0, (pos - a).dot(delta) * inverse_sq))
                point = a + delta * t
                dist = pos.distance_squared_to(point)
                if dist < best_dist:
                    best_dist, best_point, best_tangent = dist, point, tangent
            return best_point, best_tangent, best_dist

        cell = (math.floor(pos.x / 100), math.floor(pos.y / 100))
        point, tangent, distance = scan(self._near_grid.get(cell, ()))
        if distance > 160**2:
            point, tangent, distance = scan(range(len(self._segments)))
        return point.copy(), tangent.copy(), math.sqrt(distance)


def load_track(path: Path | None = None) -> Track:
    path = path or resource_root() / "data" / "canal_ring.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    points = [Vector2(p) for p in data["points"]]
    if len(points) < 4 or not 80 <= data["width"] <= 300:
        raise ValueError("Invalid road geometry")
    if any(a == b for a, b in zip(points, points[1:] + points[:1], strict=True)):
        raise ValueError("Road contains duplicate points")
    return Track(
        str(data["name"]), int(data["seed"]), float(data["width"]), rounded_path(points), path.stem
    )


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
    if track.gate_indices:
        gates = []
        for i in track.gate_indices:
            center = track.path[i]
            direction = (track.path[(i + 1) % len(track.path)] - track.path[i - 1]).normalize()
            gates.append(Gate(center, direction, track.width / 2 - 12))
        return gates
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


TRACK_IDS = (
    "canal_ring",
    "walled_bazaar",
    "ring_express",
    "karachi_seafront",
    "islamabad_margalla",
    "murree_hill",
)


def load_tracks() -> tuple[Track, ...]:
    return tuple(load_track(resource_root() / "data" / f"{name}.json") for name in TRACK_IDS)


def visual_path(path, tolerance=3, max_segment=100):
    """Simplify render geometry without changing the physics or checkpoint path."""

    def reduce(points):
        if len(points) <= 2:
            return points
        a, b = points[0], points[-1]
        delta = b - a
        length_sq = delta.length_squared()
        if not length_sq:
            return [a, b]
        distances = [
            p.distance_to(a + delta * max(0, min(1, (p - a).dot(delta) / length_sq)))
            for p in points[1:-1]
        ]
        index = max(range(len(distances)), key=distances.__getitem__) + 1
        if distances[index - 1] <= tolerance:
            return [a, b]
        return reduce(points[: index + 1])[:-1] + reduce(points[index:])

    mid = len(path) // 2
    reduced = reduce(path[: mid + 1])[:-1] + reduce(path[mid:] + path[:1])[:-1]
    result = []
    for i, a in enumerate(reduced):
        b = reduced[(i + 1) % len(reduced)]
        count = max(1, math.ceil(a.distance_to(b) / max_segment))
        result.extend(a.lerp(b, j / count) for j in range(count))
    return result
