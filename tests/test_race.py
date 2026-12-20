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
    for _ in range(300):
        car.step(Input(throttle=1), track)
    assert not car.reversing
    assert car.speed_kmh > reverse_speed
    for _ in range(120):
        car.step(Input(throttle=1), track)
    initial = car.nitro
    car.step(Input(throttle=1, nitro=True), track)
    assert car.boosting
    assert car.nitro < initial


def drive_circuit():
    """Follow the centerline with a deterministic test controller."""
    from gullyshift.session import Driver

    track = load_track()
    car = Car.at_start(track)
    race = Race(track, countdown=0)
    driver = Driver(car, 0, 135)
    for _ in range(120 * 300):
        previous = car.position.copy()
        driver.step(track, [], STEP)
        race.step(previous, car, STEP)
        if race.finished:
            return race
    pytest.fail(f"Circuit did not finish, lap {race.completed}, gate {race.next_gate}")


def test_drivable_circuit_and_records(tmp_path):
    race = drive_circuit()
    assert race.completed == LAPS
    assert len(race.lap_times) == LAPS
    assert all(20 < lap < 110 for lap in race.lap_times)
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
    from scripts.physics_trace import straight

    track = straight()
    car = Car(Vector2(1000, 0), 0, Vector2(100 / 0.36, 0))
    score = DriftScore()
    effects = Effects(1)
    for i in range(240):
        t = i * STEP
        steer = 0.7 if t < 0.65 else -0.15
        car.step(Input(throttle=0.5, steer=steer, handbrake=0.2 <= t < 0.5), track)
        score.step(
            car.sliding, car.velocity.length(), STEP, car.impact, car.slip_angle, not car.reversing
        )
        effects.step(car, STEP)
    assert score.total > 0
    assert effects.marks
    assert len(effects.marks) <= 360
    assert len(effects.puffs) <= 48
