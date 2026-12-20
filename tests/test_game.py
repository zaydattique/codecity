import pygame
import pytest

from gullyshift.app import Game
from gullyshift.config import Settings, load_settings
from gullyshift.physics import Input


@pytest.fixture
def game(tmp_path):
    pygame.display.init()
    pygame.font.init()
    instance = Game(Settings(), tmp_path / "settings.json")
    yield instance
    pygame.quit()


def key(game, value):
    game.event(pygame.event.Event(pygame.KEYDOWN, key=value))


def test_menu_settings_and_persistence(game):
    game.draw()
    key(game, pygame.K_DOWN)
    key(game, pygame.K_RETURN)
    assert game.screen == "settings"
    key(game, pygame.K_RIGHT)
    assert game.window.get_size() == (960, 540)
    key(game, pygame.K_DOWN)
    key(game, pygame.K_LEFT)
    key(game, pygame.K_DOWN)
    key(game, pygame.K_LEFT)
    saved = load_settings(game.path)
    assert saved == Settings(1, 0, 60)
    game.draw()
    key(game, pygame.K_ESCAPE)
    assert game.screen == "menu"


def test_drive_pause_restart(game):
    key(game, pygame.K_RETURN)
    assert game.screen == "drive"
    start = game.car.position.copy()
    game.update(0.08, Input(throttle=1))
    assert game.car.position != start
    key(game, pygame.K_ESCAPE)
    assert game.screen == "pause"
    paused = game.car.position.copy()
    game.update(0.1, Input(throttle=1))
    assert game.car.position == paused
    key(game, pygame.K_DOWN)
    key(game, pygame.K_RETURN)
    assert game.screen == "drive"
    assert game.car.position == start
    game.draw()


def test_resized_viewport_mouse_selects(game):
    game.window = pygame.display.set_mode((960, 540), pygame.RESIZABLE)
    game.draw()
    game.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(90, 270)))
    assert game.screen == "settings"


def test_keyboard_mapping(monkeypatch):
    from gullyshift.app import keyboard_input

    class Keys:
        def __getitem__(self, key):
            return key in (pygame.K_w, pygame.K_d, pygame.K_SPACE)

    monkeypatch.setattr(pygame.key, "get_pressed", lambda: Keys())
    assert keyboard_input() == Input(throttle=1, steer=1, handbrake=True)


def test_settings_mouse_arrows(game):
    key(game, pygame.K_DOWN)
    key(game, pygame.K_RETURN)
    game.draw()
    game.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(1110, 225)))
    assert game.settings.resolution == 1
    game.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(870, 169)))
    assert game.settings.resolution == 0
