"""Physical acceptance traces use real fixed-step inputs and SI thresholds."""

import math
from dataclasses import replace

import pytest
from pygame import Vector2

from gullyshift.physics import STEP, Car, Input
from gullyshift.race import DriftScore, Race
from gullyshift.records import save_event
from gullyshift.session import resolve_contact
from gullyshift.track import Track
from gullyshift.vehicle import METRES_PER_UNIT, VEHICLES, Damage
from scripts.physics_trace import straight


def moving(speed, **kwargs):
    return Car(Vector2(1000, 0), 0, Vector2(speed / (3.6 * METRES_PER_UNIT), 0), **kwargs)


@pytest.mark.parametrize("vehicle", VEHICLES)
def test_acceleration_braking_and_top_speed(vehicle):
    track = straight()
    car = moving(0, vehicle=VEHICLES[vehicle])
    marks = {}
    for i in range(120 * 45):
        car.step(Input(throttle=1), track)
        for speed in (60, 100):
            if car.speed_kmh >= speed:
                marks.setdefault(speed, i * STEP)
    # Economy hatchbacks have intentionally slower acceleration.
    assert 2 < marks[60] < (12 if vehicle in ("alto", "wagon") else 7)
    assert 5 < marks[100] < (40 if vehicle in ("alto", "wagon") else 16)
    assert (
        (110 if vehicle in ("alto", "wagon") else 140)
        < car.speed_kmh
        <= car.tune.top_speed * METRES_PER_UNIT * 3.6 + 1
    )
    dry, wet = moving(100), moving(100)
    for _ in range(120 * 6):
        dry.step(Input(brake=True), track)
        wet.step(Input(brake=True), track, wet=True)
        if dry.speed_kmh < 1 and wet.speed_kmh < 1:
            break
    assert wet.position.x > dry.position.x
    assert (dry.position.x - 1000) * METRES_PER_UNIT < 60


@pytest.mark.parametrize("sign", [-1, 1])
def test_handbrake_release_countersteer_and_recovery(sign):
    car = moving(100)
    track = straight()
    post_release = []
    previous_lock = 0
    score = DriftScore()
    for i in range(360):
        t = i * STEP
        steer = sign * (0.7 if t < 0.65 else -0.15 if t < 1.5 else 0)
        car.step(Input(throttle=0.5, steer=steer, handbrake=0.2 <= t < 0.5), track)
        score.step(car.sliding, car.velocity.length(), STEP, car.impact, car.slip_angle)
        if 0.5 <= t < 1.5:
            post_release.append(abs(math.degrees(car.slip_angle)))
        if i == 60:
            previous_lock = car.rear_lock
    assert previous_lock > 0.5
    assert sum(10 <= angle <= 35 for angle in post_release) >= 20
    assert car.rear_lock < 0.02
    assert abs(math.degrees(car.slip_angle)) < 5
    assert score.total > 0


def test_fwd_understeers_relative_to_rwd_under_power():
    track = straight()
    base = VEHICLES["raat"]
    cars = [moving(100, vehicle=replace(base, drive=drive)) for drive in ("FWD", "RWD")]
    for _ in range(120):
        for car in cars:
            car.step(Input(throttle=1, steer=0.5), track)
    assert cars[0].yaw_rate < cars[1].yaw_rate
    assert abs(cars[0].slip_angle) < abs(cars[1].slip_angle)


def test_low_speed_reverse_spin_and_repeatability():
    track = straight()
    cars = [moving(0) for _ in range(2)]
    for i in range(600):
        control = Input(brake=True, steer=0.8) if i < 180 else Input(throttle=1, steer=-1)
        for car in cars:
            car.step(control, track)
            assert all(
                math.isfinite(n)
                for n in (
                    *car.position,
                    *car.velocity,
                    car.heading,
                    car.yaw_rate,
                    car.slip_angle,
                    car.rpm,
                )
            )
        if i == 170:
            assert cars[0].reversing
    assert cars[0].position == cars[1].position
    assert cars[0].heading == cars[1].heading


def test_scrape_total_and_dnf_are_persistent_and_idempotent(tmp_path):
    scrape = Damage()
    scrape.contact(Vector2(0, -1), 0, 2.5, tangent_speed=10, dt=0.1)
    assert 0 < scrape.right < 5 and scrape.scratches > 0 and not scrape.totaled
    track = Track(
        "Wall", 1, 160, [Vector2(0, 0), Vector2(10000, 0), Vector2(10000, 10000), Vector2(0, 10000)]
    )
    car = Car(Vector2(1000, 67), math.pi / 2, Vector2(0, 200))
    race = Race(track, countdown=0)
    previous = car.position.copy()
    car.step(Input(), track)
    race.step(previous, car, STEP)
    assert car.damage.totaled and race.dnf and race.finished
    state = (car.position.copy(), car.damage.front, car.damage.engine, race.elapsed)
    car.step(Input(throttle=1), track)
    race.step(previous, car, STEP)
    assert state == (car.position, car.damage.front, car.damage.engine, race.elapsed)
    with pytest.raises(ValueError, match="DNF"):
        save_event(
            tmp_path / "events.json", tmp_path / "legacy.json", "canal_ring", "circuit", race, 1
        )
    assert not (tmp_path / "events.json").exists()


def test_swept_wall_and_car_contact_prevent_tunnelling():
    track = straight()
    track.scenery = [{"kind": "barrier", "x": 1100, "y": 0, "rotation": 1}]
    car = Car(Vector2(1000, 0), 0, Vector2(5000, 0))
    car.step(Input(), track, 0.05)
    assert car.damage.totaled and car.position.x < 1100
    a = Car(Vector2(50, 0), 0, Vector2(200, 0))
    b = Car(Vector2(-50, 0), math.pi, Vector2(-200, 0))
    resolve_contact(a, b, Vector2(-50, 0), Vector2(50, 0), STEP)
    assert a.damage.totaled and b.damage.totaled
    assert a.position.x < b.position.x


def test_scoring_rejects_reverse_spin_and_collision():
    score = DriftScore()
    for _ in range(120):
        score.step(True, 150, STEP, angle=0.3, forward=False)
        score.step(True, 150, STEP, angle=2)
    assert score.total == 0
    for _ in range(120):
        score.step(True, 150, STEP, angle=0.3)
    assert score.total > 0
    score.step(True, 150, STEP, impact=80, angle=0.3)
    assert score.total == 0


def test_surface_and_assist_are_independent():
    track = straight()
    dry, grass, wet = moving(100), moving(100), moving(100)
    for _ in range(45):
        dry.step(Input(steer=0.6), track)
        grass.step(Input(steer=0.6, grass=True), track)
        wet.step(Input(steer=0.6), track, wet=True)
    assert abs(grass.yaw_rate) < abs(dry.yaw_rate)
    assert abs(wet.yaw_rate) < abs(dry.yaw_rate)
    assert not dry.assist


def test_half_step_converges_without_recovery_snap():
    track = straight()
    cars = []
    for dt in (STEP, STEP / 2):
        car = moving(100)
        for i in range(round(2 / dt)):
            t = i * dt
            car.step(
                Input(throttle=0.5, steer=0.7 if t < 0.65 else -0.15, handbrake=0.2 <= t < 0.5),
                track,
                dt,
            )
        cars.append(car)
    assert cars[0].position.distance_to(cars[1].position) * METRES_PER_UNIT < 0.3
    assert abs(cars[0].heading - cars[1].heading) < 0.02


def test_game_crash_shows_dnf_without_reward(tmp_path):
    import pygame

    from gullyshift.app import Game
    from gullyshift.config import Settings
    from gullyshift.physics import RADIUS

    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(Settings(volume=0), tmp_path / "settings.json")
        game.start()
        game.race.countdown = 0
        center, tangent = game.track.sample(100)
        normal = Vector2(-tangent.y, tangent.x)
        game.car.position = center + normal * (game.track.width / 2 - RADIUS - 0.1)
        game.car.heading = math.atan2(normal.y, normal.x)
        game.car.velocity = normal * 200
        game.update(0.02, Input())
        assert game.screen == "results" and game.race.dnf
        assert not game.events_path.exists() and not game.garage_path.exists()
        game.draw()
        game.start()
        assert not game.car.damage.totaled and game.car.damage.condition == 100
    finally:
        pygame.quit()
