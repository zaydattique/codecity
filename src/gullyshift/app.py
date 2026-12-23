"""Game loop, input routing and screen composition."""

import argparse
import copy
import math
import sys
import tempfile
import time
import uuid
from dataclasses import replace
from pathlib import Path

import pygame
from pygame import Vector2

from gullyshift import design as d
from gullyshift.audio import Audio
from gullyshift.career import MEDALS, award, gold_times
from gullyshift.career_ui import CareerScreen
from gullyshift.city_scene import THEMES
from gullyshift.config import Settings, load_settings, save_settings, settings_path
from gullyshift.controls import ControlsScreen, defaults, input_for, load_controls
from gullyshift.diagnostics import (
    graphics_info,
    log_failure,
    log_graphics,
    logger,
    verify_resources,
)
from gullyshift.effects import Effects
from gullyshift.events_ui import EventScreen
from gullyshift.garage import Profile, load_catalog, load_profile, save_profile
from gullyshift.garage_ui import GarageScreen
from gullyshift.local import LocalSession
from gullyshift.physics import STEP, Car, Input
from gullyshift.race import Race, format_time
from gullyshift.records import load_events, save_event
from gullyshift.render import Camera, SceneStreet
from gullyshift.resources import load_font
from gullyshift.session import MODE_IDS, MODES, Session
from gullyshift.studio_data import compile_track, saved_tracks, track_directory
from gullyshift.studio_ui import Studio
from gullyshift.track import Track, load_tracks
from gullyshift.vehicle import VEHICLES
from gullyshift.weather import Weather


class Game:
    def __init__(self, settings: Settings, path: Path):
        settings.validate()
        self.settings = settings
        self.path = path
        self.gpu = None
        self.fullscreen = False
        self.fps = 0.0
        self.frame_ms = 0.0
        self.context_rebuilds = 0
        self.backend_switches = 0
        self.backend_type = None
        self.context_recovery_pending = False
        self.minimized = False
        self.asset_identity = verify_resources()
        self.open_display(d.RESOLUTIONS[settings.resolution])
        self.canvas = self.make_canvas()
        self.fonts = {size: load_font(size) for size in (18, 22, 26, 32, 42, 64, 78)}
        self.audio = Audio(settings.volume)
        self.audio.configure(settings)
        self.controls_path = path.with_name("controls.json")
        try:
            self.bindings = load_controls(self.controls_path)
            self.controls_error = ""
        except ValueError as exc:
            self.bindings, self.controls_error = defaults(), str(exc)
        self.controls_screen = None
        self.weather = Weather(settings.quality)
        self.local_cameras = []
        self.local_effects = []
        city_order = {track_id: i for i, track_id in enumerate(THEMES)}
        self.builtin_tracks = tuple(
            sorted(load_tracks(), key=lambda track: city_order.get(track.id, len(city_order)))
        )
        self.track_directory = track_directory(path)
        self.tracks = self.builtin_tracks
        self.studio = None
        self.test_track = None
        self.refresh_tracks()
        self.track = self.tracks[0]
        self.event_mode = 0
        self.event_track = 0
        self.event_screen = None
        self.events_path = path.with_name("events.json")
        self.legacy_path = path.with_name("records.json")
        self.records_error = ""
        try:
            self.entries = load_events(self.events_path, self.legacy_path)
        except ValueError as exc:
            self.entries = {}
            self.records_error = str(exc)
        self.catalog = load_catalog()
        self.garage_path = path.with_name("garage.json")
        self.garage_error = ""
        try:
            self.profile = load_profile(self.garage_path, self.catalog)
        except ValueError:
            self.profile = Profile()
            self.garage_error = "Garage save is invalid. Recover to keep a backup."
        self.garage = None
        self.reward = 0
        self.receipt = None
        self.rewards_enabled = True
        self.difficulty = 1
        self.street = SceneStreet(self.track, settings.quality)
        self.car = self.make_car()
        self.camera = Camera(self.street, self.car)
        self.race = Race(self.track)
        self.effects = Effects(settings.quality)
        self.route_key = None
        self.route_image = None
        self.rear = False
        self.result_message = ""
        self.record_values = {}
        self.screen = "menu"
        self.selected = 0
        self.setting = 0
        self.running = True
        self.accumulator = 0.0
        self.message = ""
        self.preview_key = None

    def make_canvas(self):
        return pygame.Surface(d.SIZE, pygame.SRCALPHA, 32)

    def open_display(self, size, *, recovering=False):
        from gullyshift.gl_renderer import Renderer

        if self.gpu is not None:
            try:
                self.gpu.release()
            except Exception:
                if not recovering:
                    raise
                logger().exception("Lost-context resource cleanup")
            self.gpu = None
            pygame.display.quit()
            pygame.display.init()
            self.context_rebuilds += 1
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE
        )
        flags = pygame.OPENGL | pygame.DOUBLEBUF
        flags |= pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE
        try:
            self.window = pygame.display.set_mode(size, flags, vsync=0)
        except pygame.error as exc:
            raise RuntimeError(
                f"No OpenGL 3.3 core window. Adapter and GL version unavailable. {exc}"
            ) from exc
        self.gpu = Renderer()
        if self.backend_type is not None and type(self.gpu) is not self.backend_type:
            self.backend_switches += 1
            raise RuntimeError("Graphics backend changed during rebuild")
        self.backend_type = type(self.gpu)
        pygame.display.set_caption("GULLYSHIFT: Drift League")
        log_graphics(self)

    def capture_surface(self):
        """Explicit synchronous capture for verification, never normal rendering."""
        return self._capture

    def refresh_tracks(self):
        docs, self.track_errors = saved_tracks(self.track_directory)
        self.tracks = self.builtin_tracks + tuple(compile_track(doc) for doc in docs)
        if hasattr(self, "event_track") and self.event_track >= len(self.tracks):
            self.event_track = 0

    def label(self, text, size, color, pos, align="topleft"):
        key = (text, size, color)
        if not hasattr(self, "label_cache"):
            self.label_cache = {}
        image = self.label_cache.get(key)
        if image is None:
            image = self.fonts[size].render(text, True, color)
            if len(self.label_cache) >= 384:
                del self.label_cache[next(iter(self.label_cache))]
            self.label_cache[key] = image
        self.canvas.blit(image, image.get_rect(**{align: pos}))

    def menu(self):
        c = self.canvas
        c.fill(d.CHARCOAL)
        spec = next(car for car in self.catalog if car.id == self.profile.active)
        if self.car.appearance != self.profile.builds[spec.id].appearance(spec):
            self.car = self.make_car()
            self.camera = Camera(self.street, self.car)
        self.gpu.drive(
            (440, 24, 840, 608),
            self.camera,
            self.car,
            None,
            (),
            None,
            self.settings,
            showcase=0.63 + math.sin(pygame.time.get_ticks() * 0.0003) * 0.19,
        )
        c.fill((0, 0, 0, 0), (440, 24, 840, 608))
        pygame.draw.rect(c, d.CHARCOAL, (0, 0, 440, 720))
        pygame.draw.rect(c, d.ORANGE, (48, 54, 38, 7))
        self.label("GULLYSHIFT", 78, d.WHITE, (45, 75))
        self.label("DRIFT LEAGUE", 32, d.ORANGE, (49, 159))
        pygame.draw.line(c, d.LINE, (48, 221), (394, 221), 2)
        for i, title in enumerate(
            ("Play", "Garage", "Settings", "Records", "Track Studio", "Career", "Quit")
        ):
            y = 244 + i * 52
            if i == self.selected:
                pygame.draw.rect(c, d.PANEL, (40, y, 360, 46))
                pygame.draw.rect(c, d.ORANGE, (40, y, 5, 46))
                pygame.draw.polygon(c, d.ORANGE, [(365, y + 15), (375, y + 23), (365, y + 31)])
            self.label(title, 42, d.WHITE if i == self.selected else d.MUTED, (60, y + 4))
        pygame.draw.line(c, d.LINE, (48, 610), (394, 610), 2)
        self.label("ENTER  Select", 22, d.MUTED, (48, 620))
        self.label(f"{self.profile.credits} CR", 32, d.ORANGE, (48, 650))
        if self.message:
            self.label("Check Settings", 18, d.ORANGE, (200, 680))
        pygame.draw.rect(c, d.CHARCOAL, (440, 0, 840, 24))
        pygame.draw.rect(c, d.CHARCOAL, (440, 632, 840, 88))
        pygame.draw.rect(c, d.ORANGE, (466, 658, 5, 34))
        self.label(self.track.name.upper(), 32, d.WHITE, (482, 656))

    def settings_screen(self):
        c = self.canvas
        c.fill(d.CHARCOAL)
        self.label("Settings", 64, d.WHITE, (64, 45))
        pygame.draw.line(c, d.ORANGE, (64, 136), (1208, 136), 3)
        values = [
            f"{d.RESOLUTIONS[self.settings.resolution][0]} x "
            f"{d.RESOLUTIONS[self.settings.resolution][1]}",
            "High  /  Info",
            f"{self.settings.volume}%",
            ("Day", "Night")[self.settings.lighting],
            "Rain" if self.settings.rain else "Dry",
            "Open",
            "On" if self.settings.assist else "Off",
            ("Narrow", "Normal", "Wide")[self.settings.fov],
            f"{self.settings.engine}%",
            f"{self.settings.effects}%",
            f"{self.settings.music}%",
        ]
        for i, (name, value) in enumerate(
            zip(
                (
                    "Resolution",
                    "Graphics",
                    "Volume",
                    "Lighting",
                    "Weather",
                    "Controls",
                    "Stability",
                    "Camera FOV",
                    "Engine",
                    "Effects",
                    "Menu music",
                ),
                values,
                strict=True,
            )
        ):
            y = 185 + i * 44
            height = 42
            if i == self.setting:
                pygame.draw.rect(c, d.PANEL, (64, y, 1144, height))
                pygame.draw.rect(c, d.ORANGE, (64, y, 5, height))
            self.label(name, 32, d.WHITE, (88, y + 7))
            self.label(
                value, 32, d.ORANGE if i == self.setting else d.MUTED, (1078, y + 7), "topright"
            )
            if i not in (1, 5):
                self.label("<", 26, d.MUTED, (1100, y + 11))
                self.label(">", 26, d.MUTED, (1154, y + 11))
        self.label(
            "Up / Down  Select     Left / Right  Change     Enter  Open     Esc  Back",
            22,
            d.MUTED,
            (64, 686),
        )
        if self.message:
            self.label(self.message[:90], 18, d.ORANGE, (820, 686))
        else:
            self.label("F11  Full screen", 18, d.MUTED, (1000, 686))

    def graphics_screen(self):
        self.canvas.fill(d.CHARCOAL)
        self.label("Graphics information", 64, d.WHITE, (64, 45))
        info = graphics_info(self)
        rows = (
            ("Version", info["version"]),
            ("Build", info["build_sha"]),
            (
                "Backend / profile",
                f"{info['backend']} / {info['configured_profile']} set / "
                f"{info['effective_profile']} active",
            ),
            ("GL_VENDOR", info["gl_vendor"]),
            ("GL_RENDERER / adapter", info["gl_renderer"]),
            ("GL_VERSION", info["gl_version"]),
            ("Output", str(info["output"])),
            ("Last scene target", str(info["scene"])),
            (
                "Passes",
                f"Shadow {info['passes'].get('shadow', False)} / "
                f"Reflection {info['passes'].get('reflection', False)} / High AA and effects",
            ),
            ("Performance", f"{self.fps:.1f} FPS   {self.frame_ms:.2f} ms"),
            ("Context rebuilds", str(self.context_rebuilds)),
        )
        for i, (name, value) in enumerate(rows):
            self.label(name, 26, d.MUTED, (64, 148 + i * 43))
            self.label(str(value)[:100], 26, d.WHITE, (350, 148 + i * 43))
        self.label("Esc  Back", 22, d.MUTED, (64, 680))

    def open_controls(self):
        self.controls_screen = ControlsScreen(self.bindings)
        self.controls_screen.message = self.controls_error
        self.screen = "controls"

    def render_car(self, car):
        return car.interpolated(self.accumulator / STEP) if self.screen == "drive" else car

    def local_driving(self):
        c = self.canvas
        for i, (car, race, camera, effects) in enumerate(
            zip(
                self.session.cars,
                self.session.races,
                self.local_cameras,
                self.local_effects,
                strict=True,
            )
        ):
            gate = race.gates[race.next_gate] if not race.finished else None
            camera.fov = self.settings.fov
            self.gpu.drive(
                (0, i * 360, 1280, 360),
                camera,
                self.render_car(car),
                gate,
                (self.render_car(self.session.cars[1 - i]),),
                effects,
                self.settings,
                self.local_rear[i] and self.screen == "drive",
            )
            if self.settings.rain:
                c.set_clip((0, i * 360, 1280, 360))
                self.weather.draw(c, 0, True, camera, car)
                c.set_clip(None)
            y = i * 360
            pygame.draw.rect(c, d.CHARCOAL, (16, y + 12, 190, 65))
            pygame.draw.rect(c, d.ORANGE, (16, y + 12, 4, 65))
            self.label(f"P{i + 1}  {car.speed_kmh}", 32, d.WHITE, (28, y + 14))
            pygame.draw.rect(c, d.LINE, (28, y + 58, 160, 6))
            pygame.draw.rect(c, d.ORANGE, (28, y + 58, round(160 * car.nitro / 100), 6))
            self.label("NITRO", 18, d.MUTED, (132, y + 32))
            if race.drift.total:
                self.label(
                    f"DRIFT {int(race.drift.chain * race.drift.multiplier)}  "
                    f"x{race.drift.multiplier}  BANK {race.drift.banked}",
                    22,
                    d.ORANGE,
                    (220, y + 14),
                )
            pygame.draw.rect(c, d.CHARCOAL, (1000, y + 12, 264, 65))
            self.label(
                f"P{self.session.live_place(i)}  LAP {race.lap} / 3", 26, d.WHITE, (1010, y + 12)
            )
            status = (
                f"FINISHED  {format_time(race.elapsed)}"
                if race.finished
                else (f"CP {(race.next_gate - 1) % len(race.gates)} / {len(race.gates) - 1}")
            )
            self.label(status, 18, d.ORANGE, (1010, y + 46))
            if race.countdown > 0:
                self.label(str(math.ceil(race.countdown)), 64, d.WHITE, (640, y + 150), "center")
                b = self.bindings[i]
                hints = "  ".join(
                    pygame.key.name(b[a]).upper() for a in ("accelerate", "left", "brake", "right")
                )
                self.label(hints, 18, d.WHITE, (640, y + 270), "center")
        pygame.draw.line(c, d.ORANGE, (0, 359), (1280, 359), 2)
        if self.screen == "pause":
            self.draw_pause()

    def route_map(self, canvas):
        key = self.track.id
        if self.route_key != key:
            self.route_key = key
            path = self.track.path
            left = min(p.x for p in path)
            top = min(p.y for p in path)
            width = max(p.x for p in path) - left
            height = max(p.y for p in path) - top
            scale = min(132 / max(width, 1), 100 / max(height, 1))
            self.route_transform = (left, top, scale)
            self.route_image = pygame.Surface((152, 120), pygame.SRCALPHA)
            points = [(10 + (p.x - left) * scale, 10 + (p.y - top) * scale) for p in path]
            pygame.draw.lines(self.route_image, d.CHARCOAL, True, points, 9)
            pygame.draw.lines(self.route_image, d.WHITE, True, points, 4)
        canvas.blit(self.route_image, (1108, 530))
        left, top, scale = self.route_transform
        p = self.car.position
        pygame.draw.circle(
            canvas,
            d.ORANGE,
            (round(1118 + (p.x - left) * scale), round(540 + (p.y - top) * scale)),
            4,
        )

    def driving(self):
        if self.session.mode == "local":
            self.local_driving()
            return
        c = self.canvas
        gate = self.race.gates[self.race.next_gate] if not self.race.finished else None
        self.camera.fov = self.settings.fov
        self.gpu.drive(
            (0, 0, 1280, 720),
            self.camera,
            self.render_car(self.car),
            gate,
            tuple(self.render_car(v) for v in self.session.vehicles),
            self.effects,
            self.settings,
            self.rear and self.screen == "drive",
        )
        if self.settings.rain:
            self.weather.draw(c, 0, True, self.camera, self.car)
        # Compact dial, perimeter tachometer and independent reserve.
        center = (142, 590)
        pygame.draw.circle(c, d.CHARCOAL, center, 108)
        for i in range(32):
            unit = Vector2(1, 0).rotate(142 + i * 8.25)
            color = (d.ORANGE if i > 25 else d.WHITE) if i / 32 < self.car.rpm / 6800 else d.LINE
            pygame.draw.line(c, color, center + unit * (83 if i % 4 else 77), center + unit * 95, 5)
        self.label(str(self.car.speed_kmh), 78, d.WHITE, (142, 572), "center")
        self.label("KM/H", 18, d.MUTED, (142, 611), "center")
        self.label(
            "R" if self.car.reversing else f"G{self.car.gear}", 32, d.ORANGE, (142, 644), "center"
        )
        self.label(f"{int(self.car.rpm)} RPM", 18, d.MUTED, (142, 674), "center")
        pygame.draw.polygon(c, d.CHARCOAL, [(25, 23), (265, 23), (238, 89), (25, 89)])
        self.label(f"BODY   {int(self.car.damage.condition)}%", 22, d.WHITE, (40, 31))
        self.label("NITRO", 18, d.ORANGE, (40, 59))
        pygame.draw.rect(c, d.LINE, (101, 66, 122, 6))
        pygame.draw.rect(c, d.ORANGE, (101, 66, round(122 * self.car.nitro / 100), 6))
        pygame.draw.polygon(c, d.CHARCOAL, [(1000, 20), (1260, 20), (1260, 127), (1030, 127)])
        pygame.draw.line(c, d.ORANGE, (1000, 20), (1030, 127), 4)
        if self.session.mode == "drift":
            self.label("DRIFT CHALLENGE", 22, d.WHITE, (1048, 26))
        elif self.session.mode == "circuit":
            self.label(
                f"P{self.session.rank} / 4    LAP {self.race.lap} / 3", 22, d.WHITE, (1048, 26)
            )
        else:
            self.label("TIME TRIAL", 26, d.WHITE, (1048, 26))
        self.label(
            format_time(
                max(0, self.race.time_limit - self.race.elapsed)
                if self.race.time_limit
                else self.race.lap_elapsed
            ),
            32,
            d.ORANGE,
            (1048, 58),
        )
        self.label(
            f"CP {(self.race.next_gate - 1) % len(self.race.gates)} / {len(self.race.gates) - 1}",
            18,
            d.MUTED,
            (1048, 97),
        )
        self.route_map(c)
        if self.race.drift.chain or self.session.mode == "drift":
            pygame.draw.polygon(c, d.CHARCOAL, [(24, 103), (423, 103), (407, 149), (24, 149)])
            self.label(
                f"DRIFT  {int(self.race.drift.chain * self.race.drift.multiplier)}   "
                f"x{self.race.drift.multiplier}   BANK {self.race.drift.banked}   "
                f"{math.degrees(self.car.slip_angle):.0f}°",
                32,
                d.ORANGE,
                (36, 108),
            )
        if self.rear:
            self.label("Rear", 22, d.WHITE, (1248, 669), "topright")
        if self.race.countdown > 0:
            self.label(str(math.ceil(self.race.countdown)), 78, d.WHITE, (640, 260), "center")
        elif self.race.elapsed < 0.7:
            self.label("GO", 78, d.ORANGE, (640, 260), "center")
        if self.screen == "pause":
            self.draw_pause()

    def draw_pause(self):
        c = self.canvas
        pygame.draw.rect(c, d.CHARCOAL, (420, 208, 440, 300))
        pygame.draw.rect(c, d.ORANGE, (420, 208, 5, 300))
        self.label("Paused", 64, d.WHITE, (460, 226))
        for i, text in enumerate(
            ("Resume", "Restart", "Track Studio" if self.test_track else "Main menu")
        ):
            color = d.ORANGE if i == self.selected else d.MUTED
            self.label(text, 32, color, (460, 312 + i * 52))
        self.label("Enter  Select", 18, d.MUTED, (460, 478))

    def results(self):
        c = self.canvas
        c.fill(d.CHARCOAL)
        self.label(
            "Local Race Complete"
            if self.session.mode == "local"
            else (
                "Vehicle totaled"
                if self.race.dnf
                else (
                    "Test Drive Complete"
                    if self.test_track
                    else MODES[self.event_mode] + " Complete"
                )
            ),
            64,
            d.WHITE,
            (64, 45),
        )
        if self.session.mode == "local":
            self.local_results()
            return
        if self.race.dnf:
            if self.gpu:
                wreck = copy.copy(self.car)
                wreck.position = Vector2()
                wreck.heading = 0
                rect = (460, 225, 734, 366)
                self.gpu.garage(
                    rect, wreck, 2.36 if wreck.damage.front >= wreck.damage.rear else 0.6
                )
                c.fill((0, 0, 0, 0), rect)
            self.label("DNF  /  Restart to race again", 32, d.ORANGE, (80, 175))
            pygame.draw.line(c, d.ORANGE, (64, 136), (1208, 136), 3)
            for i, text in enumerate(
                ("Restart", "Track Studio" if self.test_track else "Main menu")
            ):
                self.label(
                    text, 32, d.ORANGE if i == self.selected else d.MUTED, (80, 435 + i * 53)
                )
            self.label("Enter  Select", 22, d.MUTED, (80, 550))
            return
        pygame.draw.line(c, d.ORANGE, (64, 136), (1208, 136), 3)
        rows = [
            ("Total time", format_time(self.race.elapsed)),
            (
                "Best lap",
                format_time(min(self.race.lap_times)) if self.race.lap_times else "No lap",
            ),
            ("Drift score", str(self.race.drift.total)),
        ]
        if self.session.mode == "circuit":
            rows.append(("Position", f"P{self.session.rank} / 4"))
        for i, (name, value) in enumerate(rows):
            y = 175 + i * 60
            self.label(name, 26, d.MUTED, (80, y))
            self.label(value, 32, d.WHITE, (585, y - 2), "topright")
        pygame.draw.rect(c, d.PANEL, (630, 160, 578, 366))
        self.label("Race rewards", 32, d.WHITE, (652, 178))
        if self.receipt:
            self.label(MEDALS[self.receipt.medal], 26, d.ORANGE, (1186, 182), "topright")
            names = {
                "base": "Finish",
                "position": "Position",
                "clean": "Clean run",
                "tier": "Medal / score",
                "first": "First event",
            }
            parts = [(names[k], v) for k, v in self.receipt.parts.items() if v]
            for i, (name, value) in enumerate(parts):
                y = 226 + i * 40
                self.label(name, 26, d.MUTED, (652, y))
                self.label(f"+{value} CR", 26, d.WHITE, (1186, y), "topright")
            self.label(f"Earned  +{self.reward} CR", 32, d.ORANGE, (652, 434))
        else:
            self.label("No career reward", 26, d.MUTED, (652, 235))
        self.label(f"Wallet  {self.profile.credits} CR", 26, d.WHITE, (652, 482))
        winner_car = copy.copy(self.car)
        winner_car.position = Vector2()
        winner_car.heading = 0
        rect = (320, 416, 285, 144)
        self.gpu.garage(rect, winner_car, 0.68)
        c.fill((0, 0, 0, 0), rect)
        for i, text in enumerate(("Restart", "Track Studio" if self.test_track else "Main menu")):
            self.label(text, 32, d.ORANGE if i == self.selected else d.MUTED, (80, 435 + i * 53))
        self.label("Enter  Select", 22, d.MUTED, (80, 550))
        if self.result_message:
            self.label(self.result_message[:100], 22, d.ORANGE, (80, 610))

    def local_results(self):
        c = self.canvas
        winner = self.session.order[0] if self.session.order else None
        result = (
            "No finishers"
            if winner is None
            else "Draw"
            if isinstance(winner, tuple)
            else f"Player {winner + 1} wins"
        )
        self.label(result, 32, d.ORANGE, (1208, 62), "topright")
        pygame.draw.line(c, d.ORANGE, (64, 136), (1208, 136), 3)
        for i, race in enumerate(self.session.races):
            y = 185 + i * 90
            place = "DNF" if race.dnf else f"P{self.session.place(i)}"
            self.label(f"Player {i + 1}  /  {place}", 32, d.WHITE, (80, y))
            self.label(format_time(race.elapsed), 32, d.ORANGE, (1180, y), "topright")
            self.label(
                "DNF"
                if race.dnf
                else (
                    f"Best lap  {format_time(min(race.lap_times))}" if race.lap_times else "No lap"
                ),
                22,
                d.MUTED,
                (80, y + 40),
            )
        for i, text in enumerate(("Restart", "Main menu")):
            self.label(text, 32, d.ORANGE if i == self.selected else d.MUTED, (80, 435 + i * 53))
        self.label("Enter  Select", 22, d.MUTED, (80, 550))

    def draw(self, *, capture=False):
        width, height = pygame.display.get_window_size()
        scale = min(width / d.SIZE[0], height / d.SIZE[1])
        size = (max(1, round(d.SIZE[0] * scale)), max(1, round(d.SIZE[1] * scale)))
        self.viewport = pygame.Rect(0, 0, *size)
        self.viewport.center = (width // 2, height // 2)
        import moderngl

        from gullyshift.gl_renderer import GraphicsContextError

        try:
            self.draw_frame(capture)
        except (GraphicsContextError, moderngl.Error):
            if not self.context_recovery_pending:
                raise
            logger().exception(
                "GL context failed after resize or restore; rebuilding same renderer"
            )
            self.context_recovery_pending = False
            self.open_display((width, height), recovering=True)
            self.canvas = self.make_canvas()
            self.draw_frame(capture)
        self.context_recovery_pending = False
        key = (width, height, self.gpu.target.size if self.gpu.target else None)
        if getattr(self, "_logged_size", None) != key:
            self._logged_size = key
            log_graphics(self)

    def track_preview(self, track, rect):
        key = (id(track), self.profile.active, repr(self.profile.builds[self.profile.active]))
        if self.preview_key != key:
            street = SceneStreet(track, self.settings.quality)
            car = self.make_car(track)
            camera = Camera(street, car)
            self.preview_scene = (camera, car)
            self.preview_key = key
        camera, car = self.preview_scene
        self.gpu.drive(rect, camera, car, None, (), None, self.settings)
        self.canvas.fill((0, 0, 0, 0), rect)

    def draw_frame(self, capture):
        frame_start = time.perf_counter()
        self.gpu.begin(self.viewport, self.window.get_height())
        self.canvas.fill((0, 0, 0, 0))
        if self.screen == "menu":
            self.menu()
        elif self.screen == "settings":
            self.settings_screen()
        elif self.screen == "graphics":
            self.graphics_screen()
        elif self.screen == "controls":
            self.controls_screen.draw(self.canvas, self.label)
        elif self.screen == "studio":
            self.studio.draw(self.canvas, self.label)
        elif self.screen == "career":
            self.career.draw(self.canvas, self.label)
            track = self.tracks[self.career.selection()[0]]
            self.track_preview(track, (913, 487, 315, 108))
        elif self.screen == "garage":
            self.garage.draw(self.canvas, self.label)
            if self.gpu:
                car = Car(
                    Vector2(), 0, appearance=self.garage.preview().appearance(self.garage.spec)
                )
                rect = (436, 144, 793, 268)
                self.gpu.garage(rect, car, self.garage.angle)
                self.canvas.fill((0, 0, 0, 0), rect)
                self.label(self.garage.spec.class_name, 22, d.WHITE, (450, 150))
        elif self.screen in ("events", "records"):
            self.event_screen.draw(self.canvas, self.label, self.entries)
            if self.screen == "events":
                self.track_preview(self.tracks[self.event_screen.track], (905, 442, 323, 157))
            if self.screen == "records" and self.records_error:
                self.label(self.records_error[:85], 22, d.ORANGE, (48, 620))
        elif self.screen == "results":
            self.results()
        else:
            self.driving()
        start = time.perf_counter()
        self.gpu.present(self.canvas)
        if capture:
            self._capture = self.gpu.capture()
        swap = time.perf_counter()
        pygame.display.flip()
        self.present_ms = (time.perf_counter() - swap) * 1000
        self.overlay_ms = (swap - start) * 1000
        self.ui_ms = (start - frame_start) * 1000 - getattr(self.gpu, "submission_ms", 0)

    def make_car(self, track=None):
        spec = next(car for car in self.catalog if car.id == self.profile.active)
        build = self.profile.builds[spec.id]
        car = Car.at_start(
            track or self.track, build.tune(spec), build.appearance(spec), VEHICLES[spec.id]
        )
        car.assist = self.settings.assist
        return car

    def start(self):
        target = self.test_track or self.tracks[self.event_track]
        if self.track is not target:
            self.track = target
            self.street = SceneStreet(self.track, self.settings.quality)
        self.car = self.make_car()
        self.camera = Camera(self.street, self.car)
        if self.event_mode == 3 and not self.test_track:
            second = self.make_car()
            pos, tangent = next(self.track.grid_slots())
            side = Vector2(-tangent.y, tangent.x)
            self.car.position = pos + side * 50
            self.car.heading = math.atan2(tangent.y, tangent.x)
            second.position = pos
            second.heading = self.car.heading
            second.appearance = replace(second.appearance, paint=(second.appearance.paint + 1) % 4)
            self.session = LocalSession(self.track, self.car, second, self.settings.rain)
            self.local_cameras = [Camera(self.street, car) for car in self.session.cars]
            self.local_effects = [Effects(self.settings.quality) for _ in range(2)]
            self.camera = self.local_cameras[0]
        else:
            self.session = Session(
                self.track,
                self.car,
                "time_trial" if self.test_track else MODE_IDS[self.event_mode],
                wet=self.settings.rain,
                difficulty=self.difficulty,
            )
        self.weather = Weather(self.settings.quality)
        self.local_rear = [False, False]
        self.race = self.session.race
        self.effects = Effects(self.settings.quality)
        self.rear = False
        self.result_message = ""
        self.record_values = {}
        self.reward = 0
        self.receipt = None
        self.run_id = uuid.uuid4().hex
        self.accumulator = 0
        self.screen = "drive"
        self.selected = 0

    def activate(self):
        self.audio.select()
        if self.screen == "menu":
            if self.selected == 0:
                self.event_screen = EventScreen(
                    self.tracks, self.event_mode, self.event_track, difficulty=self.difficulty
                )
                self.screen = "events"
            elif self.selected == 1:
                self.garage = GarageScreen(
                    self.catalog, self.profile, self.garage_path, self.garage_error
                )
                self.screen = "garage"
            elif self.selected == 2:
                self.screen, self.setting = "settings", 0
            elif self.selected == 3:
                self.event_screen = EventScreen(
                    self.tracks, self.event_mode, self.event_track, records=True
                )
                self.screen = "records"
            elif self.selected == 4:
                self.studio = Studio(self.track_directory)
                self.screen = "studio"
            elif self.selected == 5:
                self.career = CareerScreen(self.tracks, self.profile)
                self.screen = "career"
            else:
                self.running = False
        elif self.screen == "results":
            if self.selected == 0:
                self.start()
            else:
                self.return_from_drive()
        elif self.screen == "pause":
            if self.selected == 0:
                self.screen = "drive"
            elif self.selected == 1:
                self.start()
            else:
                self.return_from_drive()

    def return_from_drive(self):
        if self.test_track:
            self.test_track = None
            self.screen = "studio"
        else:
            self.screen, self.selected = "menu", 0

    def leave_studio(self):
        self.refresh_tracks()
        self.test_track = None
        self.track = self.tracks[0]
        self.street = SceneStreet(self.track, self.settings.quality)
        self.car = self.make_car()
        self.camera = Camera(self.street, self.car)
        self.screen, self.selected = "menu", 4

    def studio_result(self, result):
        if result == "exit":
            self.leave_studio()
        elif isinstance(result, Track):
            self.test_track = result
            self.start()

    def begin_event(self):
        self.test_track = None
        self.difficulty = self.event_screen.difficulty
        self.event_mode = self.event_screen.mode
        self.event_track = self.event_screen.track
        self.audio.select()
        self.start()

    def begin_career(self):
        self.test_track = None
        self.event_track, self.event_mode = self.career.selection()
        self.audio.select()
        self.start()

    def change_setting(self, direction):
        old = copy.copy(self.settings)
        if self.setting == 0:
            self.settings.resolution = (self.settings.resolution + direction) % len(d.RESOLUTIONS)
        elif self.setting == 1:
            self.screen = "graphics"
            return
        elif self.setting == 2:
            self.settings.volume = max(0, min(100, self.settings.volume + direction * 5))
        elif self.setting == 3:
            self.settings.lighting = 1 - self.settings.lighting
        elif self.setting == 4:
            self.settings.rain = not self.settings.rain
        elif self.setting == 6:
            self.settings.assist = not self.settings.assist
        elif self.setting >= 8:
            field = ("engine", "effects", "music")[self.setting - 8]
            setattr(
                self.settings,
                field,
                max(0, min(100, getattr(self.settings, field) + direction * 5)),
            )
        elif self.setting == 7:
            self.settings.fov = (self.settings.fov + direction) % 3
        else:
            self.open_controls()
            return
        try:
            save_settings(self.path, self.settings)
        except OSError as exc:
            self.settings = old
            self.message = f"Could not save settings: {exc}"
            return
        self.message = ""
        if old.resolution != self.settings.resolution:
            self.open_display(d.RESOLUTIONS[self.settings.resolution])
            self.canvas = self.make_canvas()
            self.viewport = self.window.get_rect()
        self.weather = Weather(self.settings.quality)
        self.audio.configure(self.settings)
        self.audio.select()

    def event(self, event):
        if event.type == pygame.WINDOWMINIMIZED:
            self.minimized = True
            if self.screen == "drive":
                self.screen, self.selected = "pause", 0
        if event.type in (
            pygame.WINDOWSIZECHANGED,
            pygame.WINDOWRESTORED,
            pygame.WINDOWFOCUSGAINED,
        ):
            self.minimized = False
            self.context_recovery_pending = True
        if event.type == pygame.WINDOWFOCUSLOST and self.screen == "drive":
            self.screen, self.selected = "pause", 0
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self.fullscreen = not self.fullscreen
            self.open_display(d.RESOLUTIONS[self.settings.resolution])
            self.canvas = self.make_canvas()
            return
        if self.screen == "graphics" and event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.screen = "settings"
            return
        if self.screen == "controls" and event.type != pygame.QUIT:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE and not self.controls_screen.waiting:
                    self.screen = "settings"
                else:
                    self.controls_screen.key(event.key, self.controls_path)
                    self.bindings = self.controls_screen.bindings
            elif (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and hasattr(self, "viewport")
            ):
                x, y = event.pos
                if self.viewport.collidepoint(x, y):
                    self.controls_screen.click(
                        (
                            (x - self.viewport.x) * 1280 / self.viewport.width,
                            (y - self.viewport.y) * 720 / self.viewport.height,
                        )
                    )
            return
        if self.screen == "studio" and event.type != pygame.QUIT:
            if event.type in (pygame.KEYDOWN, pygame.TEXTINPUT):
                self.studio_result(self.studio.key(event))
            elif event.type in (
                pygame.MOUSEBUTTONDOWN,
                pygame.MOUSEBUTTONUP,
                pygame.MOUSEMOTION,
                pygame.MOUSEWHEEL,
            ) and hasattr(self, "viewport"):
                pos = getattr(event, "pos", pygame.mouse.get_pos())
                logical = (
                    (pos[0] - self.viewport.x) * 1280 / self.viewport.width,
                    (pos[1] - self.viewport.y) * 720 / self.viewport.height,
                )
                self.studio_result(self.studio.mouse(event, logical))
            return
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN:
            key = event.key
            if key == pygame.K_ESCAPE:
                if self.screen == "drive":
                    self.screen, self.selected = "pause", 0
                elif self.screen == "pause":
                    self.screen = "drive"
                elif self.screen in (
                    "settings",
                    "results",
                    "garage",
                    "events",
                    "records",
                    "career",
                ):
                    self.screen, self.selected = (
                        "menu",
                        {"garage": 1, "settings": 2, "records": 3, "career": 5}.get(self.screen, 0),
                    )
                else:
                    self.running = False
            elif self.screen in ("menu", "pause", "results"):
                count = {"results": 2, "menu": 7, "pause": 3}[self.screen]
                if key in (pygame.K_UP, pygame.K_w):
                    self.selected = (self.selected - 1) % count
                elif key in (pygame.K_DOWN, pygame.K_s):
                    self.selected = (self.selected + 1) % count
                elif key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.activate()
            elif self.screen in ("events", "records"):
                if self.event_screen.key(key) and self.screen == "events":
                    self.begin_event()
            elif self.screen == "career":
                if self.career.key(key):
                    self.begin_career()
            elif self.screen == "garage":
                self.garage.key(key)
                self.profile = self.garage.profile
                self.garage_error = self.garage.error
            elif self.screen == "settings":
                if key in (pygame.K_UP, pygame.K_w):
                    self.setting = (self.setting - 1) % 11
                elif key in (pygame.K_DOWN, pygame.K_s):
                    self.setting = (self.setting + 1) % 11
                elif key in (pygame.K_RETURN, pygame.K_SPACE) and self.setting in (1, 5):
                    if self.setting == 1:
                        self.screen = "graphics"
                    else:
                        self.open_controls()
                elif key in (pygame.K_LEFT, pygame.K_a):
                    self.change_setting(-1)
                elif key in (pygame.K_RIGHT, pygame.K_d):
                    self.change_setting(1)
            elif self.screen == "drive":
                if key == pygame.K_r:
                    self.start()
                elif self.session.mode == "local":
                    for i in range(2):
                        if key == self.bindings[i]["camera"]:
                            self.local_cameras[i].cycle()
                elif key == self.bindings[0]["camera"]:
                    self.camera.cycle()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.screen in (
                "menu",
                "settings",
                "pause",
                "results",
                "garage",
                "events",
                "records",
                "career",
            ) and hasattr(self, "viewport"):
                x, y = event.pos
                if self.viewport.collidepoint(x, y):
                    x = (x - self.viewport.x) * 1280 / self.viewport.width
                    y = (y - self.viewport.y) * 720 / self.viewport.height
                    if self.screen in ("events", "records"):
                        if self.event_screen.click(x, y) and self.screen == "events":
                            self.begin_event()
                    if self.screen == "career" and self.career.click(x, y):
                        self.begin_career()
                    if self.screen == "garage":
                        self.garage.click(x, y)
                        self.profile = self.garage.profile
                        self.garage_error = self.garage.error
                    if self.screen == "settings" and 64 <= x <= 1208:
                        for row in range(11):
                            top = 185 + row * 44
                            height = 42
                            if top <= y < top + height:
                                self.setting = row
                                if row == 1:
                                    self.screen = "graphics"
                                elif row == 5:
                                    self.open_controls()
                                elif x >= 1140:
                                    self.change_setting(1)
                                elif x >= 1080:
                                    self.change_setting(-1)
                                break
                    if self.screen == "pause" and 450 <= x <= 840 and 310 <= y < 468:
                        self.selected = min(2, int((y - 310) // 52))
                        self.activate()
                    if self.screen == "results" and 70 <= x <= 360 and 435 <= y < 541:
                        self.selected = min(1, int((y - 435) // 53))
                        self.activate()
                    if self.screen == "menu" and 40 <= x <= 400:
                        for i in range(7):
                            if 244 + i * 52 <= y < 290 + i * 52:
                                self.selected = i
                                self.activate()
                                break

    def update(self, elapsed: float, controls: Input, controls2: Input | None = None):
        self.audio.menu(self.screen in ("menu", "settings", "garage"))
        if self.screen == "garage":
            keys = pygame.key.get_pressed()
            self.garage.angle += (int(keys[pygame.K_e]) - int(keys[pygame.K_q]) or 0.21) * elapsed
        if self.screen != "drive":
            self.accumulator = 0
            self.audio.update_game(
                [self.car] if self.screen == "results" and self.race.dnf else [], False, dt=elapsed
            )
            return
        controls2 = controls2 or Input()
        local = self.session.mode == "local"
        self.rear = controls.rear
        if local:
            self.local_rear = [controls.rear, controls2.rear]
        # Bound work per render while retaining elapsed time across slow frames.
        # Paused/minimized sessions reset the accumulator in the branch above.
        self.weather.step(max(elapsed, 0))
        self.accumulator += max(elapsed, 0)
        steps = 0
        while self.accumulator >= STEP and steps < 60:
            steps += 1
            self.accumulator -= STEP
            if self.race.countdown > 0:
                self.race.countdown = max(0, self.race.countdown - STEP)
                if local:
                    self.session.races[1].countdown = self.race.countdown
                continue
            if local:
                self.session.step(controls, STEP, controls2)
                for car, camera, effects in zip(
                    self.session.cars, self.local_cameras, self.local_effects, strict=True
                ):
                    effects.step(car, STEP)
                    camera.follow(car, STEP)
            else:
                self.session.step(controls, STEP)
                self.effects.step(self.car, STEP)
                self.camera.follow(self.car, STEP)
            finished = self.session.finished if local else self.race.finished
            if finished:
                self.screen, self.selected = "results", 0
                if self.test_track or local or self.race.dnf:
                    break
                try:
                    self.record_values = save_event(
                        self.events_path,
                        self.legacy_path,
                        self.track.id,
                        self.session.mode,
                        self.race,
                        self.session.rank,
                    )
                    self.entries = load_events(self.events_path)
                except (OSError, ValueError) as exc:
                    self.result_message = f"Could not save records: {exc}"
                if not self.rewards_enabled or self.track.id not in gold_times():
                    break
                if self.garage_error:
                    self.result_message = "Garage reward could not be saved"
                else:
                    updated = copy.deepcopy(self.profile)
                    receipt = award(
                        updated,
                        self.run_id,
                        self.track.id,
                        self.session.mode,
                        self.race,
                        self.session.rank,
                        gold_times()[self.track.id],
                    )
                    if receipt:
                        try:
                            save_profile(self.garage_path, updated, self.catalog)
                            self.profile = updated
                            self.receipt = receipt
                            self.reward = receipt.total
                        except (OSError, ValueError) as exc:
                            self.result_message = f"Could not save garage reward: {exc}"
                break
        cars = (
            tuple(
                None if race.finished else car
                for car, race in zip(self.session.cars, self.session.races, strict=True)
            )
            if local
            else (self.car,)
        )
        self.audio.update_game(
            cars,
            self.race.countdown <= 0 and self.screen == "drive",
            self.settings.rain,
            min(max(elapsed, 0), 0.1),
            () if local else self.session.vehicles,
        )


def keyboard_input(bindings=None, player=0, single=True) -> Input:
    return input_for(bindings or defaults(), player, pygame.key.get_pressed(), single)


def run():
    parser = argparse.ArgumentParser(description="GULLYSHIFT: Drift League")
    parser.add_argument("--settings", type=Path, default=None, help="Settings file path")
    parser.add_argument("--frames", type=int, default=0, help="Exit after this many frames")
    parser.add_argument(
        "--demo", action="store_true", help="Run the isolated driving demonstration"
    )
    parser.add_argument(
        "--release-check", type=Path, help="Run release checks and write a JSON report"
    )
    parser.add_argument("--package-check", type=Path, help="Verify installed resources only")
    parser.add_argument(
        "--diagnostic-report", type=Path, help="Save live driving measurements on exit"
    )
    parser.add_argument("--capture-dir", type=Path, help="Save release-check screenshots here")
    args = parser.parse_args()
    if args.diagnostic_report and (
        args.demo or args.frames or args.package_check or args.release_check
    ):
        parser.error("Live diagnostics require ordinary interactive driving")
    if args.capture_dir and not args.release_check:
        parser.error("--capture-dir requires --release-check")
    if args.package_check:
        from gullyshift.release_check import run_package_check

        raise SystemExit(0 if run_package_check(args.package_check) else 1)
    if args.release_check:
        from gullyshift.release_check import run_check

        raise SystemExit(0 if run_check(args.release_check, args.capture_dir) else 1)
    temporary = tempfile.TemporaryDirectory(prefix="gullyshift-demo-") if args.demo else None
    path = Path(temporary.name) / "settings.json" if temporary else args.settings or settings_path()
    pygame.display.init()
    pygame.font.init()
    try:
        settings = load_settings(path)
        warning = ""
    except ValueError as exc:
        settings, warning = Settings(), str(exc)
        print(warning, file=sys.stderr)
    game = Game(settings, path)
    if path.exists() and not warning:
        save_settings(path, settings)
    game.rewards_enabled = not args.demo
    game.message = warning
    demo = None
    if args.demo:
        from gullyshift.demo import Demo

        demo = Demo(game)
    clock = pygame.time.Clock()
    frames = 0
    samples = []
    last = previous_tick = time.perf_counter()
    try:
        while game.running:
            clock.tick(60)
            update_started = time.perf_counter()
            elapsed = update_started - previous_tick
            previous_tick = update_started
            for event in pygame.event.get():
                if demo:
                    if event.type == pygame.QUIT or (
                        event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
                    ):
                        game.running = False
                else:
                    game.event(event)
            if game.minimized or not game.running:
                last = time.perf_counter()
                continue
            local = game.screen == "drive" and game.session.mode == "local"
            if demo:
                demo.update(elapsed)
                if demo.done:
                    game.running = False
            else:
                game.update(
                    elapsed,
                    keyboard_input(game.bindings, single=not local),
                    keyboard_input(game.bindings, 1, single=False) if local else Input(),
                )
            started = time.perf_counter()
            gpu_sample = bool(
                args.diagnostic_report and frames % 120 == 0 and game.screen == "drive"
            )
            game.gpu.profile_next = gpu_sample
            game.draw()
            gpu_timings = game.gpu.collect_timings() if gpu_sample else None
            game.frame_ms = elapsed * 1000
            game.fps = clock.get_fps()
            end = time.perf_counter()
            game.draw_ms = (end - started) * 1000
            if args.diagnostic_report and game.screen == "drive":
                samples.append(
                    {
                        "track": game.track.id,
                        "local": local,
                        "wet": game.settings.rain,
                        "night": bool(game.settings.lighting),
                        "output": list(game.window.get_size()),
                        "scene": list(game.gpu.target.size),
                        "frame_ms": (end - last) * 1000,
                        "update_ms": (started - update_started) * 1000,
                        "draw_ms": game.draw_ms,
                        "present_ms": game.present_ms,
                        "scene_build_ms": game.gpu.construction_ms,
                        "submission_ms": game.gpu.submission_ms - game.gpu.construction_ms,
                        "ui_ms": game.ui_ms,
                        "overlay_ms": game.overlay_ms,
                        "passes": dict(game.gpu.last_passes),
                        "gpu_pass_ms": gpu_timings,
                        "timer_sample": gpu_sample,
                    }
                )
            last = end
            frames += 1
            if args.frames > 0 and frames >= args.frames:
                break
    finally:
        if args.diagnostic_report and game.gpu:
            from gullyshift.release_check import summarise_samples, write_report

            write_report(
                args.diagnostic_report,
                {
                    "gate": "live interactive diagnostic",
                    "graphics": graphics_info(game),
                    "samples": samples,
                    "summary": summarise_samples(samples),
                    "audio_device": game.audio.available,
                    "capture": False,
                    "simulated_clock": False,
                },
            )
        if game.gpu:
            game.gpu.release()
        pygame.quit()
        if temporary:
            temporary.cleanup()


def main():
    try:
        run()
    except Exception as exc:
        log_failure(exc)
        pygame.quit()
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
