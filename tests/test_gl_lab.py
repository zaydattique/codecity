"""Opt-in isolated Linux GL shader/resource test; never a hardware release gate."""

import os

import pygame
import pytest

from gullyshift.app import Game
from gullyshift.config import Settings
from gullyshift.diagnostics import graphics_info, require_hardware
from gullyshift.garage import Appearance, Build
from gullyshift.release_check import check_view

pytestmark = pytest.mark.skipif(
    os.environ.get("GULLYSHIFT_GL_LAB") != "1",
    reason="Explicit isolated OpenGL lab run only",
)


def test_high_gl_isolated(tmp_path, monkeypatch):
    # The test harness alone permits a software GL context for shader inspection.
    # Production and package release checks must reject it.
    monkeypatch.setenv("SDL_VIDEODRIVER", "offscreen")
    pygame.display.quit()
    pygame.display.init()
    pygame.font.init()
    monkeypatch.setattr("gullyshift.gl_renderer.require_hardware", lambda ctx: None)
    game = Game(Settings(1, 1, 0), tmp_path / "settings.json")
    try:
        print("LAB only:", game.gpu.ctx.info["GL_RENDERER"], flush=True)
        with pytest.raises(RuntimeError):
            require_hardware(game.gpu.ctx)
        game.draw(capture=True)
        assert game.capture_surface().get_size() == (960, 540)
        assert game.gpu.ctx.error == "GL_NO_ERROR"
        game.selected = 4
        game.activate()
        game.studio.starter()
        game.studio_result(game.studio.action("Test Drive"))
        assert game.screen == "drive" and game.test_track
        game.draw()
        check_view(game, graphics_info(game), True, False)
        game.return_from_drive()
        game.leave_studio()
        game.event_mode = 2
        for index, track in enumerate(game.tracks):
            game.event_track = index
            game.start()
            game.settings.lighting = 0
            game.settings.rain = False
            game.draw()
            assert game.gpu.target.size == (960, 540), track.id
            check_view(game, graphics_info(game), True, False)
            assert game.gpu.last_passes["shadow"]
            game.settings.lighting = 1
            game.settings.rain = True
            game.draw()
            check_view(game, graphics_info(game), False, True)
            assert game.gpu.last_passes["reflection"], track.id
        game.screen = "menu"
        game.selected = 1
        game.activate()
        for i, spec in enumerate(game.catalog):
            game.garage.index = i
            game.draw()
            game.garage.category = 2
            game.garage.option = 2
            game.draw()
            assert spec.body in game.gpu.cars
        assert len(game.gpu.cars) == 6
        game.profile.builds["safar"] = Build()
        game.profile.active = "safar"
        game.event_mode = 3
        game.start()
        game.session.cars[1].appearance = Appearance(paint=1, wheels=2, decal=1, body=5)
        game.draw()
        assert game.gpu.target.size == (960, 270)
        assert game.gpu.last_passes["reflection"]
        # Resize by rebuilding the exact same mandatory renderer.
        game.settings.resolution = 0
        game.open_display((1280, 720))
        game.draw()
        assert game.gpu.target.size == (1280, 360)
        assert game.context_rebuilds == 1
        from gullyshift.gl_renderer import GraphicsContextError, Renderer

        def lost():
            raise GraphicsContextError("injected lost context")

        monkeypatch.setattr(game.gpu, "present", lambda canvas: lost())
        game.context_recovery_pending = True
        game.draw()
        assert type(game.gpu) is Renderer and game.context_rebuilds == 2
        assert game.gpu.target.size == (1280, 360)
    finally:
        game.gpu.release()
        pygame.quit()
