import json

import pygame
import pytest

from gullyshift.audio import Audio
from gullyshift.config import Settings, load_settings, save_settings
from gullyshift.garage import Appearance
from gullyshift.physics import Car
from scripts.legacy.car_mesh import body_mesh


def test_fov_roundtrip_and_legacy(tmp_path):
    path = tmp_path / "settings.json"
    save_settings(path, Settings(fov=2))
    assert load_settings(path).fov == 2
    old = json.loads(path.read_text())
    del old["fov"]
    path.write_text(json.dumps(old))
    assert load_settings(path).fov == 1
    with pytest.raises(ValueError):
        save_settings(path, Settings(fov=3))


def test_mesh_cache_and_wheel_variant():
    appearance = Appearance()
    assert body_mesh(appearance) is body_mesh(appearance)
    assert len(body_mesh(appearance, wheels=False)) < len(body_mesh(appearance))


def test_audio_crossfade_and_scrape():
    audio = Audio(70)
    assert audio.available
    car = Car(pygame.Vector2(), 0)
    car.rpm = 2200
    car.throttle_load = 0.7
    car.scrape_event = 6
    car.impact_event = 9
    audio.update_game([car], True)
    assert car.impact_event == car.scrape_event == 0
    assert audio.scrape_level > 0
    assert sum(c.get_busy() for c in audio.channels[:6]) == 2
    audio.update_game([car], False)
    assert not any(c.get_busy() for c in audio.channels[:6])
