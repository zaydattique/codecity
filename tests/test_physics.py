import math

from pygame import Vector2

from gullyshift.physics import STEP, Car, Input
from gullyshift.track import Track, load_track


def straight_track():
    return Track(
        "Test", 1, 160, [Vector2(0, 0), Vector2(1000, 0), Vector2(1000, 1000), Vector2(0, 1000)]
    )


def test_acceleration_braking_and_steering():
    track = straight_track()
    car = Car(Vector2(100, 0), 0)
    for _ in range(60):
        car.step(Input(throttle=1), track)
    assert 5 < car.speed_kmh < 20
    speed = car.speed_kmh
    for _ in range(4):
        car.step(Input(steer=1, brake=True), track)
    assert car.heading > 0
    assert car.speed_kmh < speed


def test_collision_keeps_car_on_road():
    track = straight_track()
    car = Car(Vector2(200, 67), math.pi / 2, Vector2(0, 300))
    car.step(Input(), track)
    assert track.nearest(car.position)[2] <= track.width / 2 - 12 + 1e-6
    assert car.damage.totaled
    assert car.velocity.length() == 0


def test_handbrake_retains_lateral_motion():
    track = straight_track()
    grip = Car(Vector2(200, 0), 0, Vector2(100, 30))
    drift = Car(Vector2(200, 0), 0, Vector2(100, 30))
    for _ in range(12):
        grip.step(Input(), track)
        drift.step(Input(handbrake=True), track)
    assert drift.velocity.y > grip.velocity.y
    assert drift.rear_lock > 0


def test_fixed_step_is_repeatable():
    track = load_track()
    cars = [Car.at_start(track), Car.at_start(track)]
    for car in cars:
        for _ in range(120):
            car.step(Input(throttle=1, steer=0.1), track, STEP)
    assert cars[0].position == cars[1].position
    assert cars[0].velocity == cars[1].velocity
