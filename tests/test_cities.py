import math

import pygame
import pytest
from pygame import Vector2

from gullyshift.app import Game
from gullyshift.city_scene import THEMES, make_scene, road_furniture, road_signs, waterside_strips
from gullyshift.config import Settings
from gullyshift.local import LocalSession
from gullyshift.physics import STEP, Car, Input
from gullyshift.session import Session
from gullyshift.track import load_tracks


@pytest.fixture(scope="module")
def cities():
    return {t.id: t for t in load_tracks() if t.id in THEMES}


def test_distinct_city_layouts_and_scenery(cities):
    assert set(cities) == set(THEMES)
    assert len({round(t.length) for t in cities.values()}) == 4
    for track in cities.values():
        props = make_scene(track)
        assert len(props) >= 15
        assert road_furniture(track)
        assert road_signs(track)
        assert bool(waterside_strips(track)) == bool(THEMES[track.id].water)
        for prop in props:
            # Lahore's bridges cross above the road.
            if track.id == "canal_ring" and track.nearest(prop.center)[2] < 1:
                assert max(z for _, vertices in prop.faces for _, z in vertices) >= 57
            else:
                assert track.nearest(prop.center)[2] >= track.width / 2


@pytest.mark.parametrize("track_id", tuple(THEMES))
def test_city_modes_weather_and_contact(cities, track_id):
    track = cities[track_id]
    for mode in ("circuit", "drift", "time_trial"):
        car = Car.at_start(track)
        session = Session(track, car, mode, wet=True)
        session.race.countdown = 0
        previous = car.position.copy()
        for _ in range(60):
            session.step(Input(throttle=1, steer=0.1), STEP)
        assert car.position.distance_to(previous) > 1
        assert session.wet
        assert len(session.race.gates) == 8
        assert len(session.rivals) == (3 if mode == "circuit" else 0)
        assert len(session.traffic) == (4 if mode != "time_trial" else 0)
    first, second = Car.at_start(track), Car.at_start(track)
    second.position += Vector2(0, 45)
    local = LocalSession(track, first, second, wet=True)
    for race in local.races:
        race.countdown = 0
    start = first.position.copy()
    for _ in range(60):
        local.step(Input(throttle=1), STEP, Input())
    assert first.position.distance_to(start) > 1
    assert all(math.isfinite(v) for car in local.cars for v in car.position)


@pytest.mark.parametrize("resolution", (0, 1))
def test_city_rendering_day_and_rain(tmp_path, resolution):
    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(Settings(resolution=resolution, volume=0), tmp_path / "settings.json")
        frames = set()
        for i, track in enumerate(game.tracks):
            if track.id not in THEMES:
                continue
            game.event_track = i
            game.start()
            game.race.countdown = 0
            for mode in (0, 1, 2):
                game.camera.mode = mode
                game.draw()
                frames.add(pygame.image.tobytes(game.canvas, "RGB"))
            game.settings.rain = True
            game.settings.lighting = 1
            game.draw()
            frames.add(pygame.image.tobytes(game.canvas, "RGB"))
            game.settings.rain = False
            game.settings.lighting = 0
        assert len(frames) == 16
    finally:
        pygame.quit()


@pytest.mark.parametrize("track_id", tuple(THEMES))
def test_city_barrier_contact_and_gate_order(cities, track_id):
    from gullyshift.race import Race

    track = cities[track_id]
    pos, tangent = track.sample(100)
    side = Vector2(-tangent.y, tangent.x)
    car = Car(pos + side * (track.width / 2 - 16), math.atan2(side.y, side.x), side * 150)
    for _ in range(30):
        car.step(Input(), track, STEP)
    assert car.impact > 0 or car.damage.condition < 100
    assert track.nearest(car.position)[2] < track.width / 2
    race = Race(track, countdown=0, target_laps=1)
    for gate in race.gates[1:] + race.gates[:1]:
        race.step(gate.center - gate.direction * 2, Car(gate.center + gate.direction * 2, 0), STEP)
    assert race.finished and race.completed == 1


@pytest.mark.parametrize("track_id", tuple(THEMES))
def test_city_circuit_with_rivals_finishes(cities, track_id):
    from gullyshift.session import Driver

    track = cities[track_id]
    car = Car.at_start(track)
    session = Session(track, car, "circuit")
    session.race.countdown = 0
    driver = Driver(car, 0, 145)
    for _ in range(120 * 300):
        session.step(driver.drive_input(track, session.vehicles, STEP), STEP)
        if session.race.finished:
            break
    assert session.race.finished and not session.race.dnf
    assert session.race.completed == 3
    assert all(rival.race.completed >= 1 for rival in session.rivals)


@pytest.mark.parametrize("track_id", tuple(THEMES))
def test_city_drift_challenge_runs_to_time(cities, track_id):
    from gullyshift.session import DRIFT_SECONDS, Driver

    track = cities[track_id]
    car = Car.at_start(track)
    session = Session(track, car, "drift")
    session.race.countdown = 0
    driver = Driver(car, 0, 100)
    for _ in range(120 * (DRIFT_SECONDS + 1)):
        controls = driver.drive_input(track, session.vehicles, STEP)
        session.step(controls, STEP)
        if session.race.finished:
            break
    assert session.race.finished and not session.race.dnf
    assert session.race.elapsed == pytest.approx(DRIFT_SECONDS, abs=STEP)


@pytest.mark.parametrize("track_id", tuple(THEMES))
def test_city_local_race_finishes_independently(cities, track_id):
    from gullyshift.session import Driver

    track = cities[track_id]
    first, second = Car.at_start(track), Car.at_start(track)
    pos, tangent = next(track.grid_slots())
    second.position = pos
    second.heading = math.atan2(tangent.y, tangent.x)
    local = LocalSession(track, first, second)
    for race in local.races:
        race.countdown = 0
    drivers = (Driver(first, -25, 120), Driver(second, 25, 110))
    for _ in range(120 * 300):
        controls = [driver.drive_input(track, [first, second], STEP) for driver in drivers]
        local.step(controls[0], STEP, controls[1])
        if local.finished:
            break
    assert local.finished and all(not race.dnf for race in local.races)
    assert all(race.completed == 3 for race in local.races)


def test_indexed_nearest_matches_full_scan(cities):
    import random

    rng = random.Random(81)
    for track in cities.values():
        for _ in range(80):
            pos = Vector2(rng.uniform(-500, 2200), rng.uniform(-500, 2000))
            point, tangent, distance = track.nearest(pos)
            expected = float("inf")
            for i, a in enumerate(track.path):
                delta = track.path[(i + 1) % len(track.path)] - a
                t = max(0, min(1, (pos - a).dot(delta) / delta.length_squared()))
                expected = min(expected, pos.distance_to(a + delta * t))
            assert distance == pytest.approx(expected, abs=1e-8)
            assert pos.distance_to(point) == pytest.approx(distance)
            assert tangent.length() == pytest.approx(1)
