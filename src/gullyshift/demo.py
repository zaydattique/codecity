"""A repeatable demonstration using the real game screens and driving model."""

from pathlib import Path

import pygame

from gullyshift.physics import Input
from gullyshift.session import Driver


def press(game, key):
    game.event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0))


class Demo:
    """Run in an isolated settings directory supplied by the caller."""

    def __init__(self, game):
        self.game = game
        self.stage = "menu"
        self.age = 0.0
        self.driver = None
        self.done = False

    def advance(self):
        game = self.game
        if self.stage == "menu":
            game.selected = 1
            press(game, pygame.K_RETURN)
            self.stage = "garage"
        elif self.stage == "garage":
            press(game, pygame.K_ESCAPE)
            game.selected = 0
            press(game, pygame.K_RETURN)
            game.event_screen.mode = 2
            self.stage = "events"
        elif self.stage == "events":
            press(game, pygame.K_RETURN)
            press(game, pygame.K_RETURN)
            self.driver = Driver(game.car, 0, 140)
            self.stage = "drive"
        elif self.stage == "drive":
            if game.screen == "results":
                self.stage = "results"
            else:
                game.camera.cycle()
        elif self.stage == "results":
            self.done = True
        self.age = 0.0

    def update(self, elapsed):
        if self.done:
            return
        game = self.game
        self.age += elapsed
        if self.stage == "drive":
            controls = (
                self.driver.drive_input(game.track, game.session.vehicles, elapsed)
                if game.race.countdown <= 0 and game.screen == "drive"
                else Input()
            )
            game.update(elapsed, controls)
            if game.screen == "results" or self.age >= 12:
                self.advance()
        else:
            game.update(elapsed, Input())
            if self.age >= (4 if self.stage == "results" else 2):
                self.advance()


def isolated_settings(directory: str) -> Path:
    return Path(directory) / "settings.json"
