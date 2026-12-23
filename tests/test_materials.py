import math
from array import array

import pygame
import pytest

from gullyshift.audio import Audio
from gullyshift.config import Settings, load_settings, save_settings
from gullyshift.garage import Appearance, load_catalog
from gullyshift.gl_renderer import Mesh, vehicle_body
from gullyshift.materials import asphalt
from gullyshift.meshpack import HEADER, decode, encode
from gullyshift.physics import STEP, Car, Input
from gullyshift.render import Camera, SceneStreet
from gullyshift.resources import resource_root
from gullyshift.track import load_track
from gullyshift.vehicle import VEHICLES
from gullyshift.vehicle_geometry import DIMENSIONS, body


@pytest.mark.parametrize("spec", load_catalog(), ids=lambda spec: spec.id)
def test_baked_geometry_and_driveline(spec):
    look = Appearance(body=spec.body)
    m = vehicle_body(look)
    source = body(Mesh(), look).weld()
    assert len(source.indices) == len(m.indices)
    assert max(m.indices) < len(m.vertices) // 12 < len(m.indices) // 2
    assert {2, 4, 7, 8}.issubset(set(m.vertices[11::12]))
    assert all(
        abs(math.hypot(*m.vertices[i : i + 3]) - 1) < 0.001 for i in range(3, len(m.vertices), 12)
    )
    assert vehicle_body(Appearance(body=spec.body, paint=1)).vertices != m.vertices
    for decal in (1, 2):
        variant = vehicle_body(Appearance(body=spec.body, decal=decal))
        assert variant.vertices == m.vertices
        assert variant.indices == m.indices
    v = VEHICLES[spec.id]
    assert DIMENSIONS[spec.body].wheelbase == pytest.approx(v.wheelbase * 10)
    assert DIMENSIONS[spec.body].radius == pytest.approx(v.wheel_radius * 10)
    c = Car.at_start(load_track(), vehicle=v)
    c.velocity = pygame.Vector2(100, 0).rotate_rad(c.heading)
    c.step(Input(steer=0.6), load_track())
    assert c.wheel_phase == pytest.approx(10 * STEP / v.wheel_radius)
    assert 0 < c.steer_angle < v.max_steer


def test_map_and_corrupt_mesh():
    assert asphalt() == (resource_root() / "assets" / "aggregate.rgba").read_bytes()
    for channel in range(4):
        assert len(set(asphalt()[channel::4])) > 40
    packed = encode(vehicle_body(Appearance()))
    for bad in (b"", HEADER.pack(b"GSM1", 999999, 3), packed[:-15], packed + b"x"):
        with pytest.raises(ValueError):
            decode(bad, Mesh())
    surface = pygame.image.load(resource_root() / "assets" / "directions.png")
    assert surface.get_size() == (256, 1536)


def test_mix_roundtrip_and_continuity(tmp_path):
    path = tmp_path / "settings.json"
    s = Settings(engine=81, effects=49, music=20)
    save_settings(path, s)
    assert load_settings(path) == s
    with pytest.raises(ValueError):
        save_settings(path, Settings(music=102))
    a = Audio(75)
    a.configure(s)
    chunks = []
    a.capture = chunks.append
    c = Car.at_start(load_track())
    c.velocity = pygame.Vector2(160, 0)
    c.slip_angle = 0.31
    for i in range(24):
        c.rpm = 1200 + i * 120
        a.update_game([c], True, True, 1 / 24)
    data = array("h", b"".join(chunks))
    assert len(data) == a.rate and 800 < max(data) < 32767
    peak = a.tyre_level
    c.slip_angle = 0
    a.update_game([c], True)
    assert 0 < a.tyre_level < peak
    a.update_game([], False)
    assert not any(chunks[-1])


def test_spring_wrap_and_recovery():
    pygame.display.init()
    pygame.display.set_mode((960, 540))
    track = load_track()
    car = Car.at_start(track)
    camera = Camera(SceneStreet(track, 1), car)
    camera.heading = math.pi - 0.02
    car.heading = -math.pi + 0.02
    car.velocity = pygame.Vector2(520, 0)
    car.yaw_rate = 17
    for _ in range(125):
        camera.follow(car, STEP)
    assert abs(camera.offset) <= 5 and 0.1 < camera.spread <= 0.205
    assert abs(camera.heading - math.pi) < 0.36
    car.velocity *= 0
    car.yaw_rate = 0
    for _ in range(200):
        camera.follow(car, STEP)
    assert camera.spread < 0.001 and abs(camera.offset) < 0.001


def test_recording_clock_across_results(tmp_path):
    from gullyshift.app import Game

    pygame.display.init()
    pygame.font.init()
    g = Game(Settings(1, 1, 55), tmp_path / "settings.json")
    blocks = []
    g.audio.capture = blocks.append
    g.screen = "results"
    for _ in range(24):
        g.update(1 / 24, Input())
    assert len(b"".join(blocks)) == g.audio.rate * 2
    pygame.quit()
