"""Production path checks independent of display availability."""

import math

import pygame
import pytest

from gullyshift.audio import Audio
from gullyshift.gl_renderer import WorldMesh
from gullyshift.materials import FRAGMENT, VERTEX
from gullyshift.physics import STEP, Car, Input
from gullyshift.render import Camera
from gullyshift.track import load_track


def test_four_contact_speeds_and_interpolation():
    track = load_track()
    car = Car.at_start(track)
    car.velocity = pygame.Vector2(120, 0).rotate_rad(car.heading)
    car.yaw_rate = 0.35
    car.steer_angle = 0.23
    start = car.position.copy()
    car.step(Input(throttle=0.5, steer=0.4, handbrake=True), track, STEP)
    assert len(set(car.wheel_angles)) == 4
    end = car.position.copy()
    halfway = car.interpolated(0.5)
    assert halfway.position == start.lerp(end, 0.5)
    assert car.position == end and halfway is not car
    assert not hasattr(Camera, "render")
    assert all(math.isfinite(v) for v in halfway.wheel_angles)


def test_highway_steering_and_throttle():
    track = load_track()
    car = Car.at_start(track)
    car.velocity = pygame.Vector2(420, 0).rotate_rad(car.heading)
    car.steer_angle = 0.62 * car.vehicle.max_steer
    car.step(Input(steer=1, throttle=1), track, STEP)
    assert car.steer_angle == pytest.approx(0.62 * car.vehicle.max_steer)
    assert 0 < car.throttle_load < 1


def test_mirror_plane_culling_does_not_drop_crossing_faces():
    world = WorldMesh()
    for z in (0.55, 0.57):
        world.face([(0, 0, 0), (1, 0, z), (0, 1, 0)], (12, 12, 12))
    assert len(world.cells[("ground", (0, 0))].indices) == 3
    assert len(world.cells[(0, 0)].indices) == 3
    for shader in (VERTEX, FRAGMENT):
        assert "float patch" not in shader


def test_rival_pan_uses_listener_heading():
    player = Car(pygame.Vector2(), 0)
    rival = Car(pygame.Vector2(10, 20), 0)
    mixer = Audio(75)
    mixer.capture = lambda block: None
    mixer.update_game([player], True, rivals=[rival])
    assert mixer.pan > 0
    player.heading = math.pi
    mixer.update_game([player], True, rivals=[rival])
    assert mixer.pan < 0
