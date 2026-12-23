import json

import pygame
import pytest

from gullyshift.garage import Build, Profile, load_catalog, load_profile, save_profile
from gullyshift.garage_ui import GarageScreen
from gullyshift.physics import Car, Input
from gullyshift.track import load_track
from gullyshift.vehicle import VEHICLES


def test_catalog_and_distinct_handling():
    catalog = load_catalog()
    assert len(catalog) == 6
    assert len({c.base for c in catalog}) == 6
    track = load_track()
    cars = [Car.at_start(track, spec.base, vehicle=VEHICLES[spec.id]) for spec in catalog]
    for car in cars:
        for _ in range(60):
            car.step(Input(throttle=1), track)
    assert len({round(car.velocity.length(), 2) for car in cars}) == 6


def test_unlock_purchase_upgrade_and_persistence(tmp_path):
    catalog = load_catalog()
    profile = Profile()
    assert all(spec.id in profile.builds for spec in catalog[:3])
    with pytest.raises(ValueError, match="Insufficient"):
        profile.buy_car(catalog[3])
    profile.credits = 1200
    profile.buy_car(catalog[3])
    assert profile.active == catalog[3].id
    assert profile.credits == 300
    profile.upgrade(catalog[3].id, 0)
    build = profile.builds[catalog[3].id]
    build.paint, build.wheels, build.decal = 1, 2, 1
    assert build.tune(catalog[3]).acceleration > catalog[3].base.acceleration
    path = tmp_path / "garage.json"
    save_profile(path, profile, catalog)
    restored = load_profile(path, catalog)
    assert restored == profile
    assert restored.builds[catalog[3].id].appearance(catalog[3]).paint == 1


def test_upgrade_cost_and_limit():
    catalog = load_catalog()
    profile = Profile(credits=2000)
    for _ in range(3):
        profile.upgrade("alto", 1)
    assert profile.credits == 1050
    with pytest.raises(ValueError, match="Maximum"):
        profile.upgrade("alto", 1)
    assert profile.builds["alto"].tune(catalog[0]).grip > catalog[0].base.grip


@pytest.mark.parametrize(
    "change",
    [
        {"credits": -1},
        {"active": "missing"},
        {"finishes": True},
        {"builds": {"raat": {}}},
        {"builds": {"raat": {"paint": 9, "wheels": 0, "decal": 0, "levels": [0, 0, 0]}}},
    ],
)
def test_invalid_profiles_rejected(tmp_path, change):
    obj = {
        "credits": 0,
        "finishes": 0,
        "active": "raat",
        "builds": {"raat": {"paint": 0, "wheels": 0, "decal": 0, "levels": [0, 0, 0]}},
    }
    obj.update(change)
    path = tmp_path / "garage.json"
    path.write_text(json.dumps(obj))
    with pytest.raises(ValueError):
        load_profile(path, load_catalog())


def test_garage_preview_apply_and_recovery(tmp_path):
    catalog = load_catalog()
    path = tmp_path / "garage.json"
    screen = GarageScreen(catalog, Profile(), path)
    screen.focus = 2
    screen.move(1)
    assert screen.preview().paint == 1
    assert screen.profile.builds["alto"].paint == 0
    screen.commit()
    assert load_profile(path, catalog).builds["alto"].paint == 1
    screen.category = 3
    screen.option = 0
    screen.commit()
    assert "Insufficient" in screen.message
    path.write_text("broken")
    screen = GarageScreen(catalog, Profile(), path, "Invalid save")
    screen.commit()
    assert path.read_text() == "broken"
    screen.commit()
    assert not screen.error
    assert len(list(tmp_path.glob("garage.invalid-*.json"))) == 1
    assert load_profile(path, catalog) == Profile()


def test_game_garage_equips_and_drives(tmp_path):
    from gullyshift.app import Game
    from gullyshift.config import Settings

    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(Settings(), tmp_path / "settings.json")
        game.selected = 1
        game.activate()
        assert game.screen == "garage"
        game.draw()
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB))
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB))
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        game.start()
        assert game.car.appearance.paint == 1
        for mode in (1, 2):
            game.camera.mode = mode
            game.draw()
    finally:
        pygame.quit()


def test_failed_save_keeps_original_profile(tmp_path, monkeypatch):
    catalog = load_catalog()
    screen = GarageScreen(catalog, Profile(credits=500), tmp_path / "garage.json")
    screen.focus = 2
    screen.category = 3
    screen.option = 0

    def fail(*args):
        raise OSError("Disk unavailable")

    monkeypatch.setattr("gullyshift.garage_ui.save_profile", fail)
    screen.commit()
    assert screen.profile.credits == 500
    assert screen.profile.builds["alto"].levels == [0, 0, 0, 0]
    assert "Disk unavailable" in screen.message


def test_upgrade_changes_simulated_acceleration_and_braking():
    catalog = load_catalog()
    track = load_track()
    build = Build(levels=[2, 1, 2, 1])
    stock = Car.at_start(track, catalog[0].base)
    tuned = Car.at_start(track, build.tune(catalog[0]))
    for _ in range(120):
        stock.step(Input(throttle=0.35), track)
        tuned.step(Input(throttle=0.35), track)
    assert tuned.velocity.length() > stock.velocity.length()
    stock_speed, tuned_speed = stock.velocity.length(), tuned.velocity.length()
    for _ in range(10):
        stock.step(Input(brake=True), track)
        tuned.step(Input(brake=True), track)
    assert tuned_speed - tuned.velocity.length() > stock_speed - stock.velocity.length()


def test_all_garage_appearances_render():
    from pygame import Vector2

    from scripts.legacy.render import draw_car

    pygame.display.init()
    try:
        for spec in load_catalog():
            images = set()
            for paint in range(4):
                for wheels in range(3):
                    for decal in range(3):
                        surface = pygame.Surface((400, 260), pygame.SRCALPHA)
                        appearance = Build(paint, wheels, decal).appearance(spec)
                        draw_car(surface, Vector2(200, 160), -0.3, 4, appearance)
                        images.add(pygame.image.tobytes(surface, "RGBA"))
            assert len(images) == 36
    finally:
        pygame.quit()


def test_legacy_profile_preserves_equipment_and_balance(tmp_path):
    path = tmp_path / "garage.json"
    path.write_text(
        json.dumps(
            {
                "credits": 1840,
                "finishes": 7,
                "active": "safar",
                "builds": {
                    "raat": {"paint": 1, "wheels": 2, "decal": 1, "levels": [2, 1, 0]},
                    "safar": {"paint": 3, "wheels": 1, "decal": 2, "levels": [3, 2, 1]},
                },
            }
        )
    )
    catalog = load_catalog()
    profile = load_profile(path, catalog)
    assert (profile.credits, profile.finishes, profile.active) == (1840, 7, "safar")
    assert profile.builds["safar"] == Build(3, 1, 2, [3, 2, 1, 0])
    assert {"alto", "wagon", "badal", "raat", "safar"} <= profile.builds.keys()
    save_profile(path, profile, catalog)
    assert load_profile(path, catalog) == profile


def test_roster_meshes_and_lamps_are_distinct():
    from scripts.legacy.car_mesh import body_mesh, rear_lamps

    catalog = load_catalog()
    assert len({body_mesh(Build().appearance(spec)) for spec in catalog}) == 6
    assert len({str(rear_lamps(spec.body)) for spec in catalog}) == 6
    assert [VEHICLES[spec.id].drive for spec in catalog] == ["FWD"] * 3 + ["RWD"] * 3
    # The Pakistan Wagon R and Cultus both use the three-cylinder K10B.
    assert [VEHICLES[spec.id].cylinders for spec in catalog] == [3, 3, 3, 4, 6, 6]


def test_garage_scroll_purchase_and_suspension(tmp_path):
    catalog = load_catalog()
    screen = GarageScreen(catalog, Profile(credits=2500), tmp_path / "garage.json")
    for _ in range(4):
        screen.move(1)
    assert screen.spec.id == "mark_ii"
    assert screen.first_visible == 3
    screen.commit()
    assert screen.profile.active == "mark_ii"
    assert screen.profile.credits == 500
    screen.category = 3
    screen.focus = 2
    screen.option = 3
    screen.commit()
    assert screen.profile.builds["mark_ii"].levels == [0, 0, 0, 1]
    tuned = screen.profile.builds["mark_ii"].tune(catalog[4])
    assert tuned.grip > catalog[4].base.grip
    assert tuned.handling > catalog[4].base.handling
    assert load_profile(screen.path, catalog) == screen.profile
