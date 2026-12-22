import json

import pygame
import pytest

from gullyshift.career import award, gold_times, validate_career
from gullyshift.career_ui import CareerScreen
from gullyshift.garage import Profile, load_catalog, load_profile, save_profile
from gullyshift.physics import Car, Input
from gullyshift.race import Race
from gullyshift.session import Session
from gullyshift.track import load_tracks

RUN = "a" * 32


def finished(track, mode="circuit", seconds=80, score=0):
    race = Race(track, countdown=0, target_laps=3 if mode == "circuit" else 1)
    race.finished = True
    race.elapsed = seconds
    race.completed = 3 if mode == "circuit" else 1
    race.time_limit = 90 if mode == "drift" else None
    race.drift.banked = score
    return race


@pytest.mark.parametrize("rank,medal,position", [(1, 3, 100), (2, 2, 70), (3, 1, 40), (4, 1, 0)])
def test_circuit_rewards_and_clean_bonus(rank, medal, position):
    track = load_tracks()[0]
    profile = Profile()
    race = finished(track)
    receipt = award(profile, RUN, track.id, "circuit", race, rank, 60)
    assert (receipt.medal, receipt.parts["position"], receipt.parts["clean"]) == (
        medal,
        position,
        50,
    )
    assert receipt.total == 400 + position
    assert profile.credits == receipt.total and profile.finishes == 1
    assert award(profile, RUN, track.id, "circuit", race, rank, 60) == receipt
    assert profile.credits == receipt.total and profile.finishes == 1
    race.clean = False
    second = award(profile, "b" * 32, track.id, "circuit", race, rank, 60)
    assert second.parts["first"] == second.parts["clean"] == 0
    assert profile.finishes == 2


@pytest.mark.parametrize(
    "score,medal,total", [(99, 0, 0), (100, 1, 350), (500, 2, 450), (1200, 3, 550)]
)
def test_drift_tiers(score, medal, total):
    track = load_tracks()[0]
    profile = Profile()
    receipt = award(profile, RUN, track.id, "drift", finished(track, "drift", 90, score), 1, 60)
    assert (receipt.medal if receipt else 0) == medal
    assert profile.credits == total


@pytest.mark.parametrize("seconds,medal", [(59, 3), (60, 3), (75, 2), (76, 1)])
def test_time_trial_medals(seconds, medal):
    track = load_tracks()[0]
    profile = Profile()
    receipt = award(
        profile, RUN, track.id, "time_trial", finished(track, "time_trial", seconds), 1, 60
    )
    assert receipt.medal == medal
    assert receipt.total == 250 + (medal - 1) * 100
    assert gold_times()[track.id] > 0


def test_invalid_and_untrusted_runs_do_not_pay():
    track = load_tracks()[0]
    profile = Profile()
    race = finished(track)
    for track_id, mode, run_id, rank in (
        ("custom_" + RUN, "circuit", RUN, 1),
        (track.id, "local", RUN, 1),
        (track.id, "circuit", "bad", 1),
        (track.id, "circuit", RUN, 5),
    ):
        assert award(profile, run_id, track_id, mode, race, rank, 60) is None
    race.dnf = True
    assert award(profile, RUN, track.id, "circuit", race, 1, 60) is None
    race.dnf = False
    race.finished = False
    assert award(profile, RUN, track.id, "circuit", race, 1, 60) is None
    race.finished = True
    race.completed = 2
    assert award(profile, RUN, track.id, "circuit", race, 1, 60) is None
    race.elapsed = float("nan")
    assert award(profile, RUN, track.id, "circuit", race, 1, 60) is None
    assert profile == Profile()


def test_saved_receipt_and_first_bonus_survive_restart(tmp_path):
    catalog = load_catalog()
    track = load_tracks()[0]
    path = tmp_path / "garage.json"
    profile = Profile(credits=20)
    race = finished(track)
    receipt = award(profile, RUN, track.id, "circuit", race, 1, 60)
    save_profile(path, profile, catalog)
    restored = load_profile(path, catalog)
    assert award(restored, RUN, track.id, "circuit", race, 1, 60) == receipt
    assert restored.credits == 20 + receipt.total
    assert award(restored, RUN, track.id, "drift", race, 1, 60) is None
    assert award(restored, "b" * 32, track.id, "circuit", race, 1, 60).parts["first"] == 0


def test_legacy_wallet_and_corrupt_receipts(tmp_path):
    path = tmp_path / "garage.json"
    path.write_text(
        json.dumps(
            {
                "credits": 777,
                "finishes": 2,
                "active": "alto",
                "builds": {"alto": {"paint": 0, "wheels": 0, "decal": 0, "levels": [0, 0, 0]}},
            }
        )
    )
    profile = load_profile(path, load_catalog())
    assert profile.credits == 777 and profile.finishes == 2
    assert not profile.medals and not profile.awards
    with pytest.raises(ValueError):
        validate_career({"missing": 1}, {})
    with pytest.raises(ValueError):
        validate_career({}, {RUN: {"event": "canal_ring/circuit", "medal": 3, "parts": {}}})


def test_difficulty_changes_pace_only():
    track = load_tracks()[0]
    sessions = [Session(track, Car.at_start(track), difficulty=i) for i in range(3)]
    assert sessions[0].rivals[0].pace < sessions[1].rivals[0].pace < sessions[2].rivals[0].pace
    assert sessions[0].rivals[0].car.vehicle == sessions[2].rivals[0].car.vehicle
    with pytest.raises(ValueError):
        Session(track, sessions[0].player, difficulty=5)


def test_career_ui_selects_real_builtin_events():
    tracks = load_tracks()
    screen = CareerScreen(tracks, Profile())
    screen.click(100, 410)
    assert screen.track_id == "ring_express" and screen.mode_id == "drift"
    index, mode = screen.selection()
    assert tracks[index].id == "ring_express" and mode == 1
    assert screen.click(1000, 650)


@pytest.mark.parametrize("kind", ["demo", "studio", "local", "dnf"])
def test_game_excludes_noncareer_runs(tmp_path, kind):
    from gullyshift.app import Game
    from gullyshift.config import Settings

    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(Settings(volume=0), tmp_path / "settings.json")
        game.event_mode = 3 if kind == "local" else 2
        game.start()
        if kind == "demo":
            game.rewards_enabled = False
        if kind == "studio":
            game.test_track = game.track
        game.race.countdown = 0
        if kind == "local":
            for race in game.session.races:
                race.finished = True
        else:
            game.race.finished = True
            game.race.dnf = kind == "dnf"
            game.race.completed = 1
            game.race.elapsed = 70
        game.update(0.02, Input())
        assert game.profile.credits == 0 and not game.garage_path.exists()
    finally:
        pygame.quit()
