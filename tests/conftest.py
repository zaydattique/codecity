import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

# SDL dummy is suitable only for UI/event and simulation contracts. This double
# has no world renderer and is never part of an installed application.
import pygame
import pytest

from gullyshift.app import Game


class UiOnlyRenderer:
    def __init__(self):
        self.views = []
        self.target = None

    def begin(self, viewport, height):
        self.views.clear()

    def drive(self, rect, camera, car, gate, vehicles, effects, settings, *args, **kwargs):
        settings.validate()
        self.views.append((rect, camera.street.track.id, camera.mode, settings.rain))

    def garage(self, *args):
        pass

    def present(self, canvas):
        pass

    def release(self):
        pass


@pytest.fixture(autouse=True)
def ui_simulation_only(request, monkeypatch):
    if request.module.__name__ not in {
        "test_game",
        "test_local",
        "test_studio",
        "test_garage",
        "test_vehicle",
        "test_career",
        "test_sessions",
        "test_cities",
        "test_materials",
    }:
        return

    def open_ui(game, size):
        game.window = pygame.display.set_mode(size, pygame.RESIZABLE)
        game.gpu = UiOnlyRenderer()

    monkeypatch.setattr(Game, "open_display", open_ui)
    monkeypatch.setattr("gullyshift.app.log_graphics", lambda game: None)
