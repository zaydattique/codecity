import copy

import pygame
import pytest
from pygame import Vector2

from gullyshift.app import Game
from gullyshift.config import Settings, load_settings, save_settings
from gullyshift.controls import ControlsScreen, defaults, input_for, load_controls, save_controls
from gullyshift.local import LocalSession
from gullyshift.physics import STEP, Car, Input
from gullyshift.session import Driver
from gullyshift.track import load_track
from gullyshift.weather import Weather


def test_bindings_are_independent_and_persist(tmp_path):
    bindings = defaults()
    path = tmp_path / "controls.json"
    save_controls(path, bindings)
    assert load_controls(path) == bindings

    class Keys:
        def __getitem__(self, key):
            return key in (pygame.K_w, pygame.K_RIGHT, pygame.K_RCTRL)

    assert input_for(bindings, 0, Keys()) == Input(throttle=1)
    assert input_for(bindings, 1, Keys()) == Input(steer=1, handbrake=True)
    invalid = copy.deepcopy(bindings)
    invalid[1]["drift"] = invalid[0]["drift"]
    with pytest.raises(ValueError):
        save_controls(path, invalid)
    assert load_controls(path) == bindings


def test_controls_screen_rebind_and_reset(tmp_path):
    screen = ControlsScreen(defaults())
    path = tmp_path / "controls.json"
    screen.key(pygame.K_RETURN, path)
    screen.key(pygame.K_i, path)
    assert load_controls(path)[0]["accelerate"] == pygame.K_i
    screen.key(pygame.K_TAB, path)
    screen.key(pygame.K_RETURN, path)
    screen.key(pygame.K_i, path)
    assert "assigned" in screen.message
    screen.key(pygame.K_r, path)
    assert load_controls(path) == defaults()


def test_weather_settings_legacy_and_wet_braking(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"resolution": 0, "quality": 1, "volume": 65}')
    assert load_settings(path) == Settings()
    save_settings(path, Settings(lighting=1, rain=True))
    assert load_settings(path) == Settings(lighting=1, rain=True)
    track = load_track()
    dry, wet = Car.at_start(track), Car.at_start(track)
    dry.velocity = Vector2(100, 0).rotate_rad(dry.heading)
    wet.velocity = dry.velocity.copy()
    dry.step(Input(brake=True), track, STEP)
    wet.step(Input(brake=True), track, STEP, wet=True)
    assert wet.velocity.length() > dry.velocity.length()


def test_local_race_completes_with_independent_drivers():
    track = load_track()
    first = Car.at_start(track)
    second = Car.at_start(track)
    pos, tangent = next(track.grid_slots())
    side = Vector2(-tangent.y, tangent.x)
    first.position = pos + side * 50
    second.position = pos
    session = LocalSession(track, first, second, wet=True)
    for race in session.races:
        race.countdown = 0
    drivers = (Driver(first, 25, 130), Driver(second, -25, 120))
    for _ in range(120 * 180):
        controls = [
            d.drive_input(track, [session.cars[1 - i]], STEP) for i, d in enumerate(drivers)
        ]
        session.step(controls[0], STEP, controls[1])
        if session.finished:
            break
    assert session.finished
    assert all(r.completed == 3 for r in session.races)
    assert sorted(session.place(i) for i in range(2)) == [1, 2]
    assert all(c.velocity.length() == 0 for c in session.cars)


def test_local_pause_camera_and_weather_render(tmp_path):
    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(Settings(resolution=1, lighting=1, rain=True), tmp_path / "settings.json")
        game.event_mode = 3
        game.start()
        for race in game.session.races:
            race.countdown = 0
        game.event(pygame.event.Event(pygame.KEYDOWN, key=game.bindings[1]["camera"]))
        assert game.local_cameras[0].mode == 0
        assert game.local_cameras[1].mode == 1
        game.update(0.1, Input(throttle=1), Input(throttle=1, rear=True))
        assert game.session.cars[0].velocity.length() > 0
        assert game.session.cars[1].velocity.length() > 0
        game.draw()
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        state = [
            (c.position.copy(), r.elapsed)
            for c, r in zip(game.session.cars, game.session.races, strict=True)
        ]
        game.update(0.1, Input(throttle=1), Input(throttle=1))
        assert state == [
            (c.position, r.elapsed)
            for c, r in zip(game.session.cars, game.session.races, strict=True)
        ]
        game.draw()
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        assert game.screen == "drive"
        assert game.audio.available
    finally:
        pygame.quit()


def test_weather_clock_is_bounded():
    weather = Weather(0)
    weather.step(121)
    assert weather.clock == 1


def test_simultaneous_finish_is_a_draw(tmp_path, monkeypatch):
    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(Settings(), tmp_path / "settings.json")
        game.event_mode = 3
        game.start()
        for race in game.session.races:
            race.countdown = 0

            def finish(previous, car, dt, race=race):
                race.finished = True
                race.elapsed = 30
                race.lap_times = [10, 10, 10]

            monkeypatch.setattr(race, "step", finish)
        game.update(0.02, Input(), Input())
        assert game.screen == "results"
        assert game.session.place(0) == game.session.place(1) == 1
        assert not game.events_path.exists()
        game.draw()
    finally:
        pygame.quit()


def test_rain_reduces_lateral_grip():
    track = load_track()
    dry, wet = Car.at_start(track), Car.at_start(track)
    forward = Vector2(1, 0).rotate_rad(dry.heading)
    side = Vector2(-forward.y, forward.x)
    dry.velocity = forward * 100 + side * 50
    wet.velocity = dry.velocity.copy()
    dry.step(Input(), track, STEP)
    wet.step(Input(), track, STEP, wet=True)
    assert abs(wet.velocity.dot(side)) > abs(dry.velocity.dot(side))
