"""Render the live preview at four angles and capture real driving across the roster."""

import argparse
import math
import tempfile
from pathlib import Path

import pygame
from verify_upgrade import Settings, capture, game_for, start, step

from gullyshift.garage import Build
from gullyshift.session import Driver
from gullyshift.studio_data import read_document


def proof(g, out):
    capture(g, out / "menu.png")
    for spec in g.catalog:
        g.profile.builds[spec.id] = Build()
        g.profile.active = spec.id
        g.screen = "menu"
        g.selected = 1
        g.activate()
        sheet = pygame.Surface((1188, 402))
        for i, angle in enumerate((math.pi, 0, math.pi / 2, 0.69)):
            g.garage.angle = angle
            g.draw(capture=True)
            if not g.gpu:
                raise RuntimeError("Mandatory OpenGL renderer unavailable")
            surface = g.capture_surface()
            sheet.blit(surface, (594 * (i % 2), 201 * (i // 2)), (327, 108, 594, 201))
        pygame.image.save(sheet, out / f"{spec.id}-angles.png")
        capture(g, out / f"{spec.id}-garage.png")
        d = start(g, "canal_ring")
        for _ in range(130):
            step(g, d)
        capture(g, out / f"{spec.id}-driving.png")
    for city in (
        "canal_ring",
        "karachi_seafront",
        "islamabad_margalla",
        "murree_hill",
        "ring_express",
        "walled_bazaar",
    ):
        for wet in (False, True):
            g.settings.lighting = int(wet)
            g.settings.rain = wet
            d = start(g, city)
            for _ in range(180):
                step(g, d)
            capture(g, out / f"{city}-{'wet' if wet else 'day'}.png")
    start(g, "karachi_seafront", 3)
    capture(g, out / "local.png")
    g.screen = "menu"
    g.selected = 4
    g.activate()
    studio = g.studio
    studio.choose_theme()
    studio.choice = 2
    capture(g, out / "studio-theme.png")
    studio.apply_theme()
    studio.starter()
    studio.auto_gates()
    studio.action("Undo")
    studio.action("Redo")
    studio.action("Validate")
    assert studio.message == "Track is valid"
    capture(g, out / "studio.png")
    studio.action("Save")
    studio.text = "Hillview"
    studio.submit()
    assert studio.message == "Track saved"
    saved = studio.doc["id"]
    wallet = g.profile.credits
    export = g.path.parent / "hillview.json"
    studio.action("Export")
    studio.text = str(export)
    studio.submit()
    studio.action("Import")
    studio.text = str(export)
    studio.submit()
    assert studio.doc["id"] != saved
    studio.open_document(read_document(studio.directory / f"{saved}.json"))
    g.settings.lighting = 0
    g.settings.rain = False
    g.rewards_enabled = True
    g.studio_result(studio.action("Test Drive"))
    driver = Driver(g.car, 0, 135)
    for frame in range(24 * 100):
        step(g, driver, 1 / 24, driver.drive_input(g.track, [], 1 / 24))
        if frame == 155:
            capture(g, out / "studio-test.png")
        if g.screen == "results":
            break
    assert g.screen == "results" and not g.race.dnf and g.profile.credits == wallet
    print("test drive", g.race.elapsed, g.profile.credits)
    g.return_from_drive()
    assert g.screen == "studio"
    g.leave_studio()
    driver = start(g, saved)
    for _ in range(24 * 100):
        step(g, driver, 1 / 24, driver.drive_input(g.track, [], 1 / 24))
        if g.screen == "results":
            break
    assert g.screen == "results" and not g.race.dnf and g.profile.credits == wallet
    capture(g, out / "custom-result.png")
    print("saved trial", g.race.elapsed, g.profile.credits)
    g.gpu.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        proof(
            game_for(Path(tmp) / "settings.json", "opengl", Settings(resolution=1, volume=0)),
            args.out,
        )
