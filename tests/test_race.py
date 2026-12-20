import math

import pytest
from pygame import Vector2

from gullyshift.physics import STEP, Car, Input
from gullyshift.race import LAPS, DriftScore, Race, format_time
from gullyshift.records import load_records, save_result
from gullyshift.track import load_track, make_gates


def test_gate_direction_width_and_order():
    track = load_track()
    race = Race(track, countdown=0)
    car = Car.at_start(track)
    gate = race.gates[1]
    a, b = gate.center - gate.direction * 5, gate.center + gate.direction * 5
    assert gate.crossed(a, b)
    assert not gate.crossed(b, a)
    side = Vector2(-gate.direction.y, gate.direction.x) * (gate.half_width + 1)
    assert not gate.crossed(a + side, b + side)
    other = race.gates[2]
    car.position = other.center + other.direction * 5
    race.step(other.center - other.direction * 5, car, STEP)
    assert race.next_gate == 1
    car.position = b
    race.step(a, car, STEP)
    assert race.next_gate == 2


def test_drift_chain_banks_and_collision_cancels():
    score = DriftScore()
    for _ in range(240):
        score.step(True, 150, STEP)
    assert score.multiplier == 2
    live = score.total
    for _ in range(100):
        score.step(False, 0, STEP)
    assert score.banked == live
    score.step(True, 150, STEP)
    score.step(False, 150, STEP, impact=80)
    assert score.total == live
    assert score.multiplier == 1


def test_reverse_and_nitro():
    track = load_track()
    car = Car.at_start(track)
    for _ in range(150):
        car.step(Input(brake=True), track)
    assert car.reversing
    reverse_speed = car.speed_kmh
    for _ in range(120):
        car.step(Input(throttle=1), track)
    assert not car.reversing
    assert car.speed_kmh > reverse_speed
    initial = car.nitro
    car.step(Input(throttle=1, nitro=True), track)
    assert car.boosting
    assert car.nitro < initial


def drive_circuit():
    """Follow the centerline with a deterministic test controller."""
    track = load_track()
    car = Car.at_start(track)
    race = Race(track, countdown=0)
    for _ in range(120 * 150):
        previous = car.position.copy()
        idx = min(
            range(len(track.path)), key=lambda i: track.path[i].distance_squared_to(car.position)
        )
        distance = 0
        target = track.path[idx]
        for k in range(1, len(track.path)):
            a, b = (
                track.path[(idx + k - 1) % len(track.path)],
                track.path[(idx + k) % len(track.path)],
            )
            distance += (b - a).length()
            if distance >= 65:
                target = b
                break
        delta = target - car.position
        angle = (math.atan2(delta.y, delta.x) - car.heading + math.pi) % math.tau - math.pi
        speed = car.velocity.length()
        controls = Input(
            throttle=float(speed < 135), steer=max(-1, min(1, angle * 2.8)), brake=speed > 150
        )
        car.step(controls, track)
        race.step(previous, car, STEP)
        if race.finished:
            return race
    pytest.fail(f"Circuit did not finish, lap {race.completed}, gate {race.next_gate}")


def test_drivable_circuit_and_records(tmp_path):
    race = drive_circuit()
    assert race.completed == LAPS
    assert len(race.lap_times) == LAPS
    assert all(20 < lap < 60 for lap in race.lap_times)
    path = tmp_path / "records.json"
    saved = save_result(path, race)
    assert load_records(path) == saved
    assert saved["best_lap"] == min(race.lap_times)
    assert save_result(path, race) == saved


def test_invalid_records_are_not_overwritten(tmp_path):
    path = tmp_path / "records.json"
    path.write_text('{"best_lap": "bad"}')
    with pytest.raises(ValueError):
        load_records(path)
    assert "bad" in path.read_text()


def test_time_format_and_gate_count():
    assert format_time(65.237) == "01:05.23"
    assert format_time(-1) == "00:00.00"
    assert len(make_gates(load_track())) == 8


def test_real_handbrake_drift_scores_and_effects_are_bounded():
    from gullyshift.effects import Effects

    track = load_track()
    car = Car.at_start(track)
    score = DriftScore()
    effects = Effects(1)
    for i in range(180):
        car.step(Input(throttle=1, steer=0.4 if i >= 100 else 0, handbrake=i >= 100), track)
        score.step(car.sliding, car.velocity.length(), STEP, car.impact)
        effects.step(car, STEP)
    assert score.total > 0
    assert effects.marks
    assert len(effects.marks) <= 360
    assert len(effects.puffs) <= 48
