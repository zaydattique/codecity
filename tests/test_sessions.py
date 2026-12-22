import math

import pygame
import pytest
from pygame import Vector2

from gullyshift.app import Game
from gullyshift.config import Settings
from gullyshift.events_ui import EventScreen
from gullyshift.physics import STEP, Car, Input
from gullyshift.race import Race
from gullyshift.records import load_events, save_event
from gullyshift.session import DRIFT_SECONDS, Driver, Session, resolve_contact
from gullyshift.track import TRACK_IDS, load_tracks


def test_track_sampling_and_gate_order():
    tracks = load_tracks()
    assert tuple(t.id for t in tracks) == TRACK_IDS
    assert len({round(t.length) for t in tracks}) == len(TRACK_IDS)
    for track in tracks:
        for fraction in (0, 0.13, 0.39, 0.72, 0.98):
            distance = fraction * track.length
            pos, tangent = track.sample(distance)
            assert abs(tangent.length() - 1) < 1e-6
            assert abs(track.progress(pos) - distance) < 1e-5
        race = Race(track, countdown=0)
        assert len(race.gates) == 8
        assert all(g.half_width > 0 for g in race.gates)


@pytest.mark.parametrize("track_index", range(len(TRACK_IDS)))
def test_time_trial_finishes_by_driving(track_index):
    track = load_tracks()[track_index]
    car = Car.at_start(track)
    session = Session(track, car, "time_trial")
    session.race.countdown = 0
    controller = Driver(car, 0, 140)
    for _ in range(120 * 110):
        session.step(controller.drive_input(track, [], STEP), STEP)
        if session.race.finished:
            break
    assert session.race.finished
    assert session.race.completed == 1
    assert 20 < session.race.elapsed < 110
    assert not session.rivals and not session.traffic


def test_circuit_player_completes_real_laps():
    track = load_tracks()[0]
    car = Car.at_start(track)
    session = Session(track, car)
    session.race.countdown = 0
    controller = Driver(car, 0, 145)
    for _ in range(120 * 300):
        session.step(controller.drive_input(track, session.vehicles, STEP), STEP)
        if session.race.finished:
            break
    assert session.race.finished
    assert session.race.completed == 3
    assert all(d.race.completed >= 1 for d in session.rivals)
    assert 1 <= session.rank <= 4


@pytest.mark.parametrize("track_index", range(len(TRACK_IDS)))
def test_rivals_navigate_complete_races(track_index):
    track = load_tracks()[track_index]
    for lane, pace in ((-25, 155), (25, 165), (-25, 175)):
        car = Car.at_start(track)
        race = Race(track, countdown=0)
        driver = Driver(car, lane, pace)
        for _ in range(120 * 300):
            previous = car.position.copy()
            driver.step(track, [], STEP)
            race.step(previous, car, STEP)
            if race.finished:
                break
        assert race.finished and not race.dnf and race.completed == 3


def test_drift_timer_and_traffic():
    track = load_tracks()[1]
    car = Car.at_start(track)
    session = Session(track, car, "drift")
    session.race.countdown = 0
    assert len(session.traffic) == 4 and not session.rivals
    session.race.elapsed = DRIFT_SECONDS - STEP / 2
    session.step(Input(throttle=1), STEP)
    assert session.race.finished
    assert session.race.time_limit == DRIFT_SECONDS
    assert session.race.completed == 0


def test_contact_separates_and_transfers_velocity():
    a = Car(Vector2(0, 0), 0, Vector2(100, 0))
    b = Car(Vector2(20, 0), 0)
    resolve_contact(a, b)
    assert math.isclose(a.position.distance_to(b.position), 24)
    assert a.velocity.x < 100 and b.velocity.x > 0
    assert a.impact > 0 and b.impact > 0


def test_ai_brakes_and_recovers():
    track = load_tracks()[0]
    pos, tangent = track.sample(100)
    car = Car(pos, math.atan2(tangent.y, tangent.x), tangent * 300)
    driver = Driver(car, 0, 100)
    assert driver.drive_input(track, [], STEP).brake
    driver.stuck = 2.1
    car.velocity = Vector2()
    driver.along = 100
    car.heading += math.pi
    assert driver.drive_input(track, [], STEP).brake
    assert driver.recovery > 0


def test_event_records_and_legacy(tmp_path):
    legacy = tmp_path / "records.json"
    legacy.write_text('{"best_race": 90, "best_lap": 29, "best_drift": 400}')
    path = tmp_path / "events.json"
    assert load_events(path, legacy)["canal_ring/circuit"]["best_time"] == 90
    race = Race(load_tracks()[1], countdown=0, elapsed=32, lap_times=[32])
    entry = save_event(path, legacy, "walled_bazaar", "time_trial", race, 1)
    assert entry["best_time"] == 32
    assert "canal_ring/circuit" in load_events(path)
    race.elapsed = 40
    assert save_event(path, legacy, "walled_bazaar", "time_trial", race, 1) == entry
    path.write_text('{"invalid": {}}')
    with pytest.raises(ValueError):
        save_event(path, legacy, "walled_bazaar", "time_trial", race, 1)
    assert path.read_text() == '{"invalid": {}}'


def test_event_screen_and_game_navigation(tmp_path):
    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(Settings(), tmp_path / "settings.json")

        def key(k):
            game.event(pygame.event.Event(pygame.KEYDOWN, key=k))

        key(pygame.K_RETURN)
        assert game.screen == "events"
        key(pygame.K_DOWN)
        key(pygame.K_TAB)
        key(pygame.K_DOWN)
        game.draw()
        key(pygame.K_RETURN)
        assert game.screen == "drive"
        assert game.session.mode == "drift" and game.track.id == "karachi_seafront"
        game.draw()
        key(pygame.K_ESCAPE)
        key(pygame.K_DOWN)
        key(pygame.K_DOWN)
        key(pygame.K_RETURN)
        assert game.screen == "menu"
        for _ in range(3):
            key(pygame.K_DOWN)
        key(pygame.K_RETURN)
        assert game.screen == "records"
        game.draw()
        key(pygame.K_ESCAPE)
        assert game.selected == 3
    finally:
        pygame.quit()


def test_records_screen_selection_never_starts():
    screen = EventScreen(load_tracks(), records=True)
    assert not screen.key(pygame.K_RETURN)
    assert screen.focus == 1
