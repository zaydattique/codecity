import copy
import json

import pygame
import pytest
from pygame import Vector2

from gullyshift.app import Game
from gullyshift.config import Settings
from gullyshift.physics import STEP, Car, Input
from gullyshift.race import Race
from gullyshift.records import load_events, save_event
from gullyshift.session import Driver, Session
from gullyshift.studio_data import (
    compile_track,
    image_from_file,
    new_document,
    read_document,
    saved_tracks,
    validate_document,
    validate_png,
    write_document,
)
from gullyshift.studio_ui import TOOLS, Studio
from gullyshift.track import make_gates


def sample():
    doc = new_document()
    for i, (x, y) in enumerate(
        ((320, 320), (1120, 320), (1440, 320), (1440, 1120), (1120, 1120), (320, 1120))
    ):
        doc["nodes"].append({"x": x, "y": y, "kind": "curve", "start": i == 0, "gate": i in (1, 4)})
    return doc


def key(studio, code, mod=0):
    return studio.key(pygame.event.Event(pygame.KEYDOWN, key=code, mod=mod))


def test_geometry_validation_and_checkpoints():
    doc = sample()
    track = compile_track(doc)
    gates = make_gates(track)
    assert len(gates) == 3
    assert gates[0].center == Vector2(320, 320)
    assert gates[1].center == Vector2(1120, 320)
    assert track.gate_indices == sorted(track.gate_indices)
    bad = copy.deepcopy(doc)
    bad["nodes"][1]["gate"] = False
    with pytest.raises(ValueError, match="checkpoints"):
        validate_document(bad)
    bad = copy.deepcopy(doc)
    bad["nodes"][1]["y"] += 80
    with pytest.raises(ValueError, match="horizontally"):
        validate_document(bad)
    bad = copy.deepcopy(doc)
    bad["nodes"][1]["x"] = 1121
    with pytest.raises(ValueError, match="grid"):
        validate_document(bad)


def test_junction_requires_explicit_crossing():
    doc = new_document()
    points = (
        (320, 320),
        (1120, 320),
        (1120, 720),
        (720, 720),
        (720, 320),
        (720, 0),
        (1440, 0),
        (1440, 1120),
        (320, 1120),
    )
    for i, (x, y) in enumerate(points):
        doc["nodes"].append({"x": x, "y": y, "kind": "road", "start": i == 0, "gate": i in (2, 7)})
    with pytest.raises(ValueError, match="junction"):
        validate_document(doc)
    doc["nodes"][4]["kind"] = "junction"
    doc["nodes"].insert(1, {"x": 720, "y": 320, "kind": "junction", "gate": False, "start": False})
    validate_document(doc)


def test_custom_track_drives_to_finish():
    track = compile_track(sample())
    car = Car.at_start(track)
    session = Session(track, car, "time_trial")
    session.race.countdown = 0
    driver = Driver(car, 0, 75)
    for _ in range(120 * 160):
        session.step(driver.drive_input(track, [], STEP), STEP)
        if session.race.finished:
            break
    assert session.race.finished
    assert session.race.completed == 1


def test_barrier_collides():
    doc = sample()
    doc["scenery"].append({"x": 640, "y": 320, "kind": "barrier", "rotation": 0, "image": None})
    track = compile_track(doc)
    car = Car(Vector2(640, 300), 1.5707963, Vector2(0, 100))
    for _ in range(30):
        car.step(Input(throttle=1), track)
        if car.impact:
            break
    assert car.impact > 0
    assert car.position.y < 315


def test_portable_files_and_invalid_input(tmp_path):
    doc = sample()
    path = tmp_path / "tracks" / (doc["id"] + ".json")
    write_document(path, doc)
    assert read_document(path) == doc
    docs, errors = saved_tracks(path.parent)
    assert docs == [doc] and not errors
    (path.parent / "bad.json").write_text('{"bad": true}')
    assert len(saved_tracks(path.parent)[1]) == 1
    path.write_text("[")
    with pytest.raises(ValueError):
        read_document(path)


def test_png_validation(tmp_path):
    pygame.display.init()
    pygame.display.set_mode((1, 1))
    try:
        image = pygame.Surface((32, 32), pygame.SRCALPHA)
        image.fill((120, 75, 30, 255))
        path = tmp_path / "sprite.png"
        pygame.image.save(image, path)
        encoded = image_from_file(path)
        doc = sample()
        doc["scenery"].append(
            {"x": 240, "y": 240, "kind": "image", "rotation": 1, "image": encoded}
        )
        validate_document(doc)
        raw = path.read_bytes()
        with pytest.raises(ValueError):
            validate_png(raw[:-4])
        with pytest.raises(ValueError):
            validate_png(raw[:20] + b"x" * 300000)
    finally:
        pygame.quit()


def test_editor_history_save_import_and_export(tmp_path):
    pygame.display.init()
    try:
        studio = Studio(tmp_path / "tracks")
        studio.place(Vector2(320, 320))
        assert studio.dirty
        key(studio, pygame.K_z, pygame.KMOD_CTRL)
        assert not studio.doc["nodes"]
        key(studio, pygame.K_y, pygame.KMOD_CTRL)
        assert studio.doc["nodes"]
        studio.doc = sample()
        studio.action("Validate")
        assert studio.message == "Track is valid"
        studio.action("Save")
        studio.text = "Test Circuit"
        studio.submit()
        assert not studio.dirty
        studio.action("Export")
        studio.text = str(tmp_path / "export.json")
        studio.submit()
        exported = read_document(tmp_path / "export.json")
        assert exported["name"] == "Test Circuit"
        studio.action("Import")
        studio.text = str(tmp_path / "export.json")
        studio.submit()
        assert studio.doc["id"] != exported["id"]
        studio.action("Load")
        studio.choice = 1
        key(studio, pygame.K_RETURN)
        assert studio.modal == "replace"
        key(studio, pygame.K_y)
        assert studio.doc["id"] == exported["id"]
        assert studio.action("Test Drive").id == exported["id"]
    finally:
        pygame.quit()


def test_game_studio_test_drive_and_saved_selection(tmp_path):
    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(Settings(), tmp_path / "settings.json")
        game.selected = 4
        game.activate()
        assert game.screen == "studio"
        game.studio.doc = sample()
        game.studio.action("Save")
        game.studio.submit()
        game.draw()
        game.studio_result(game.studio.action("Test Drive"))
        assert game.screen == "drive" and game.test_track
        game.draw()
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        game.selected = 2
        game.activate()
        assert game.screen == "studio"
        game.studio_result("exit")
        assert game.screen == "menu" and len(game.tracks) == 7
        game.event_track = 6
        game.event_mode = 2
        game.start()
        assert game.track.id.startswith("custom_")
        game.race.countdown = 0
        game.race.finished = True
        game.race.elapsed = 30
        game.race.lap_times = [30]
        game.update(0.02, Input())
        entries = load_events(tmp_path / "events.json")
        assert entries[game.track.id + "/time_trial"]["best_time"] == 30
    finally:
        pygame.quit()


def test_scenery_rotation_and_invalid_record_key(tmp_path):
    studio = Studio(tmp_path)
    studio.tool = TOOLS.index("Barrier")
    studio.place(Vector2(400, 400))
    studio.tool = TOOLS.index("Move")
    studio.place(Vector2(400, 400))
    studio.rotate()
    studio.place(Vector2(480, 480))
    assert studio.doc["scenery"][0]["rotation"] == 1
    assert studio.doc["scenery"][0]["x"] == 480
    path = tmp_path / "events.json"
    path.write_text(json.dumps({"../bad/circuit": {"best_time": 2}}))
    with pytest.raises(ValueError):
        load_events(path)
    race = Race(compile_track(sample()), elapsed=20, lap_times=[20])
    save_event(
        tmp_path / "valid.json", tmp_path / "none.json", sample()["id"], "time_trial", race, 1
    )


def test_custom_image_and_scenery_render_in_all_views(tmp_path):
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((32, 32))
    try:
        sprite = pygame.Surface((96, 48), pygame.SRCALPHA)
        sprite.fill((170, 90, 40, 255))
        path = tmp_path / "image.png"
        pygame.image.save(sprite, path)
        doc = sample()
        doc["scenery"] = [
            {"x": 600, "y": 480, "kind": "image", "rotation": 1, "image": image_from_file(path)},
            {"x": 800, "y": 560, "kind": "market", "rotation": 0, "image": None},
            {"x": 960, "y": 640, "kind": "wall", "rotation": 2, "image": None},
            {"x": 560, "y": 400, "kind": "lamp", "rotation": 0, "image": None},
        ]
        game = Game(Settings(), tmp_path / "settings.json")
        game.selected = 4
        game.activate()
        game.studio.doc = doc
        game.studio_result(game.studio.action("Test Drive"))
        for mode in (1, 2):
            game.camera.mode = mode
            game.draw()
        game.rear = True
        game.draw()
        assert game.gpu.views[-1][1] == game.track.id
    finally:
        pygame.quit()


def test_editor_mouse_and_controls(tmp_path):
    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(Settings(resolution=1), tmp_path / "settings.json")
        game.selected = 4
        game.activate()
        game.draw()
        studio = game.studio
        scale = game.viewport.width / 1280

        def click(x, y):
            game.event(
                pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN, button=1, pos=(round(x * scale), round(y * scale))
                )
            )

        click(970, 140)
        assert studio.tool == TOOLS.index("Curve")
        point = studio.screen_point((800, 640))
        click(point.x, point.y)
        assert len(studio.doc["nodes"]) == 1
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F1, mod=0))
        assert studio.modal == "help"
        game.draw()
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0))
        assert not studio.modal
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0))
        assert studio.modal == "leave"
        game.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_y, mod=0))
        assert game.screen == "menu"
    finally:
        pygame.quit()
