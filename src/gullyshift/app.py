"""Game loop, input routing and screen composition."""

import argparse
import sys
from pathlib import Path

import pygame
from pygame import Vector2

from gullyshift import design as d
from gullyshift.audio import Audio
from gullyshift.config import Settings, load_settings, save_settings, settings_path
from gullyshift.illustration import coupe_art
from gullyshift.physics import STEP, Car, Input
from gullyshift.render import Camera, Street
from gullyshift.resources import load_font
from gullyshift.track import load_track


class Game:
    def __init__(self, settings: Settings, path: Path):
        self.settings = settings
        self.path = path
        self.window = pygame.display.set_mode(d.RESOLUTIONS[settings.resolution], pygame.RESIZABLE)
        pygame.display.set_caption("GULLYSHIFT: Drift League")
        self.canvas = pygame.Surface(d.SIZE).convert()
        self.fonts = {size: load_font(size) for size in (18, 22, 26, 32, 42, 64, 78)}
        self.audio = Audio(settings.volume)
        self.track = load_track()
        self.street = Street(self.track, settings.quality)
        self.car = Car.at_start(self.track)
        self.camera = Camera(self.street, self.car)
        self.screen = "menu"
        self.selected = 0
        self.setting = 0
        self.running = True
        self.accumulator = 0.0
        self.message = ""
        self.hero = self._hero_scene()
        self.title_art = pygame.Surface((530, 250), pygame.SRCALPHA)
        coupe_art(self.title_art, (0, 0))

    def _hero_scene(self):
        # A cropped view of the actual street, composed for the title screen.
        center = self.street.point(Vector2(750, 690))
        rect = pygame.Rect(round(center.x - 760), round(center.y - 550), 1520, 1100)
        crop = self.street.surface.subsurface(rect)
        return pygame.transform.smoothscale(crop, (840, 608))

    def label(self, text, size, color, pos, align="topleft"):
        image = self.fonts[size].render(text, True, color)
        self.canvas.blit(image, image.get_rect(**{align: pos}))

    def menu(self):
        c = self.canvas
        c.fill(d.CHARCOAL)
        c.blit(self.hero, (440, 24))
        # Hero coupe sits over the street artwork.
        c.blit(self.title_art, (731, 352))
        pygame.draw.rect(c, d.CHARCOAL, (0, 0, 440, 720))
        pygame.draw.rect(c, d.ORANGE, (48, 54, 38, 7))
        self.label("GULLYSHIFT", 78, d.WHITE, (45, 75))
        self.label("DRIFT LEAGUE", 32, d.ORANGE, (49, 159))
        pygame.draw.line(c, d.LINE, (48, 221), (394, 221), 2)
        for i, title in enumerate(("Play", "Settings", "Quit")):
            y = 258 + i * 74
            if i == self.selected:
                pygame.draw.rect(c, d.PANEL, (40, y, 360, 60))
                pygame.draw.rect(c, d.ORANGE, (40, y, 5, 60))
                pygame.draw.polygon(c, d.ORANGE, [(365, y + 22), (375, y + 30), (365, y + 38)])
            self.label(title, 42, d.WHITE if i == self.selected else d.MUTED, (60, y + 4))
        pygame.draw.line(c, d.LINE, (48, 566), (394, 566), 2)
        self.label("ENTER  Select", 22, d.MUTED, (48, 588))
        if self.message:
            self.label("Check Settings", 18, d.ORANGE, (48, 620))
        pygame.draw.rect(c, d.CHARCOAL, (440, 0, 840, 24))
        pygame.draw.rect(c, d.CHARCOAL, (440, 632, 840, 88))
        pygame.draw.rect(c, d.ORANGE, (466, 658, 5, 34))
        self.label(self.track.name.upper(), 32, d.WHITE, (482, 656))
        self.label("CIRCUIT 01", 22, d.MUTED, (1246, 665), "topright")

    def settings_screen(self):
        c = self.canvas
        c.fill(d.CHARCOAL)
        self.label("Settings", 64, d.WHITE, (64, 45))
        pygame.draw.line(c, d.ORANGE, (64, 136), (1208, 136), 3)
        values = [
            f"{d.RESOLUTIONS[self.settings.resolution][0]} x "
            f"{d.RESOLUTIONS[self.settings.resolution][1]}",
            ("Low", "High")[self.settings.quality],
            f"{self.settings.volume}%",
        ]
        for i, (name, value) in enumerate(
            zip(("Resolution", "Graphics", "Volume"), values, strict=True)
        ):
            y = 190 + i * 100
            if i == self.setting:
                pygame.draw.rect(c, d.PANEL, (64, y, 1144, 78))
                pygame.draw.rect(c, d.ORANGE, (64, y, 5, 78))
            self.label(name, 32, d.WHITE, (88, y + 18))
            self.label(
                value, 32, d.ORANGE if i == self.setting else d.MUTED, (1078, y + 18), "topright"
            )
            self.label("<", 26, d.MUTED, (1100, y + 22))
            self.label(">", 26, d.MUTED, (1154, y + 22))
        self.label(
            "Up / Down  Select     Left / Right  Change     Esc  Back", 22, d.MUTED, (64, 567)
        )
        if self.message:
            self.label(self.message, 22, d.ORANGE, (64, 612))
        elif not self.audio.available:
            self.label("Audio device unavailable", 22, d.MUTED, (64, 612))

    def driving(self):
        c = self.canvas
        self.camera.render(c, self.car)
        pygame.draw.rect(c, d.CHARCOAL, (20, 20, 156, 84))
        pygame.draw.rect(c, d.ORANGE, (20, 20, 4, 84))
        self.label(str(self.car.speed_kmh), 42, d.WHITE, (35, 24))
        self.label("KM/H", 18, d.MUTED, (36, 76))
        if self.car.sliding:
            self.label("DRIFT", 26, d.ORANGE, (36, 112))
        pygame.draw.rect(c, d.CHARCOAL, (20, 664, 665, 36))
        self.label(
            "W / S  Drive / Brake     A / D  Steer     Space  Handbrake     Esc  Pause",
            18,
            d.WHITE,
            (30, 670),
        )
        if self.screen == "pause":
            pygame.draw.rect(c, d.CHARCOAL, (420, 208, 440, 300))
            pygame.draw.rect(c, d.ORANGE, (420, 208, 5, 300))
            self.label("Paused", 64, d.WHITE, (460, 226))
            for i, text in enumerate(("Resume", "Restart", "Main menu")):
                color = d.ORANGE if i == self.selected else d.MUTED
                self.label(text, 32, color, (460, 312 + i * 52))

    def draw(self):
        if self.screen == "menu":
            self.menu()
        elif self.screen == "settings":
            self.settings_screen()
        else:
            self.driving()
        width, height = self.window.get_size()
        scale = min(width / d.SIZE[0], height / d.SIZE[1])
        size = (max(1, round(d.SIZE[0] * scale)), max(1, round(d.SIZE[1] * scale)))
        self.viewport = pygame.Rect(0, 0, *size)
        self.viewport.center = (width // 2, height // 2)
        self.window.fill(d.CHARCOAL)
        if size == d.SIZE:
            self.window.blit(self.canvas, self.viewport)
        else:
            pygame.transform.smoothscale(self.canvas, size, self.window.subsurface(self.viewport))
        pygame.display.flip()

    def start(self):
        self.car = Car.at_start(self.track)
        self.camera = Camera(self.street, self.car)
        self.accumulator = 0
        self.screen = "drive"
        self.selected = 0

    def activate(self):
        self.audio.select()
        if self.screen == "menu":
            if self.selected == 0:
                self.start()
            elif self.selected == 1:
                self.screen, self.setting = "settings", 0
            else:
                self.running = False
        elif self.screen == "pause":
            if self.selected == 0:
                self.screen = "drive"
            elif self.selected == 1:
                self.start()
            else:
                self.screen, self.selected = "menu", 0

    def change_setting(self, direction):
        old = Settings(self.settings.resolution, self.settings.quality, self.settings.volume)
        if self.setting == 0:
            self.settings.resolution = (self.settings.resolution + direction) % len(d.RESOLUTIONS)
        elif self.setting == 1:
            self.settings.quality = (self.settings.quality + direction) % 2
        else:
            self.settings.volume = max(0, min(100, self.settings.volume + direction * 5))
        try:
            save_settings(self.path, self.settings)
        except OSError as exc:
            self.settings = old
            self.message = f"Could not save settings: {exc}"
            return
        self.message = ""
        if old.resolution != self.settings.resolution:
            self.window = pygame.display.set_mode(
                d.RESOLUTIONS[self.settings.resolution], pygame.RESIZABLE
            )
            self.viewport = self.window.get_rect()
        if old.quality != self.settings.quality:
            self.street = Street(self.track, self.settings.quality)
            self.camera = Camera(self.street, self.car)
            self.hero = self._hero_scene()
        self.audio.set_volume(self.settings.volume)
        self.audio.select()

    def event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            key = event.key
            if key == pygame.K_ESCAPE:
                if self.screen == "drive":
                    self.screen, self.selected = "pause", 0
                elif self.screen == "pause":
                    self.screen = "drive"
                elif self.screen == "settings":
                    self.screen, self.selected = "menu", 0
                else:
                    self.running = False
            elif self.screen in ("menu", "pause"):
                if key in (pygame.K_UP, pygame.K_w):
                    self.selected = (self.selected - 1) % 3
                elif key in (pygame.K_DOWN, pygame.K_s):
                    self.selected = (self.selected + 1) % 3
                elif key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.activate()
            elif self.screen == "settings":
                if key in (pygame.K_UP, pygame.K_w):
                    self.setting = (self.setting - 1) % 3
                elif key in (pygame.K_DOWN, pygame.K_s):
                    self.setting = (self.setting + 1) % 3
                elif key in (pygame.K_LEFT, pygame.K_a):
                    self.change_setting(-1)
                elif key in (pygame.K_RIGHT, pygame.K_d):
                    self.change_setting(1)
            elif self.screen == "drive" and key == pygame.K_r:
                self.start()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.screen in ("menu", "settings") and hasattr(self, "viewport"):
                x, y = event.pos
                if self.viewport.collidepoint(x, y):
                    x = (x - self.viewport.x) * 1280 / self.viewport.width
                    y = (y - self.viewport.y) * 720 / self.viewport.height
                    if self.screen == "settings" and 64 <= x <= 1208 and 190 <= y < 468:
                        row = int((y - 190) // 100)
                        if row < 3 and (y - 190) % 100 < 78:
                            self.setting = row
                            if x >= 1140:
                                self.change_setting(1)
                            elif x >= 1080:
                                self.change_setting(-1)
                    if self.screen == "menu" and 40 <= x <= 400:
                        for i in range(3):
                            if 258 + i * 74 <= y <= 318 + i * 74:
                                self.selected = i
                                self.activate()
                                break

    def update(self, elapsed: float, controls: Input):
        if self.screen != "drive":
            self.accumulator = 0
            self.audio.update_engine(0, False)
            return
        self.accumulator += min(max(elapsed, 0), 0.1)
        while self.accumulator >= STEP:
            self.car.step(controls, self.track)
            self.camera.follow(self.car, STEP)
            self.accumulator -= STEP
        self.audio.update_engine(self.car.velocity.length(), True)


def keyboard_input() -> Input:
    keys = pygame.key.get_pressed()
    return Input(
        float(keys[pygame.K_w] or keys[pygame.K_UP]),
        float(keys[pygame.K_d] or keys[pygame.K_RIGHT])
        - float(keys[pygame.K_a] or keys[pygame.K_LEFT]),
        bool(keys[pygame.K_s] or keys[pygame.K_DOWN]),
        bool(keys[pygame.K_SPACE]),
    )


def main():
    parser = argparse.ArgumentParser(description="GULLYSHIFT: Drift League")
    parser.add_argument("--settings", type=Path, default=None, help="Settings file path")
    parser.add_argument("--frames", type=int, default=0, help="Exit after this many frames")
    args = parser.parse_args()
    path = args.settings or settings_path()
    pygame.display.init()
    pygame.font.init()
    try:
        settings = load_settings(path)
        warning = ""
    except ValueError as exc:
        settings, warning = Settings(), str(exc)
        print(warning, file=sys.stderr)
    game = Game(settings, path)
    game.message = warning
    clock = pygame.time.Clock()
    frames = 0
    try:
        while game.running:
            elapsed = clock.tick(60) / 1000
            for event in pygame.event.get():
                game.event(event)
            game.update(elapsed, keyboard_input())
            game.draw()
            frames += 1
            if args.frames > 0 and frames >= args.frames:
                break
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
