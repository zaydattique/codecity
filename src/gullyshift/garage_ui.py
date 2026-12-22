"""Interactive garage selection and live vehicle preview."""

import copy
import time

import pygame
from pygame import Vector2

from gullyshift import design as d
from gullyshift.car_mesh import body_mesh
from gullyshift.garage import (
    DECALS,
    MAX_LEVEL,
    PAINT_NAMES,
    PAINTS,
    UPGRADE_COSTS,
    UPGRADES,
    WHEELS,
    Build,
    save_profile,
)

CATEGORIES = ("Paint", "Wheels", "Decals", "Upgrades")
OPTIONS = (PAINT_NAMES, WHEELS, DECALS, UPGRADES)


class GarageScreen:
    def __init__(self, catalog, profile, path, error=""):
        self.catalog = catalog
        self.profile = profile
        self.path = path
        self.error = error
        self.message = error
        self.index = next(i for i, car in enumerate(catalog) if car.id == profile.active)
        self.category = 0
        self.option = 0
        self.focus = 0
        self.angle = -0.3
        self.recovering = False
        self.preview_key = None
        self.preview_image = None
        self.sync_option()

    @property
    def first_visible(self):
        return max(0, min(self.index - 1, len(self.catalog) - 3))

    @property
    def spec(self):
        return self.catalog[self.index]

    @property
    def build(self):
        return self.profile.builds.get(self.spec.id, Build())

    def preview(self):
        build = copy.deepcopy(self.build)
        if self.category < 3:
            setattr(build, ("paint", "wheels", "decal")[self.category], self.option)
        return build

    def sync_option(self):
        self.option = (self.build.paint, self.build.wheels, self.build.decal, 0)[self.category]

    def move(self, direction):
        if self.focus == 0:
            self.index = (self.index + direction) % len(self.catalog)
            self.sync_option()
        elif self.focus == 1:
            self.category = (self.category + direction) % len(CATEGORIES)
            self.sync_option()
        else:
            self.option = (self.option + direction) % len(OPTIONS[self.category])
        self.message = self.error

    def commit(self):
        if self.error:
            if not self.recovering:
                self.recovering = True
                self.message = "Recover garage? Enter to back up the invalid save."
                return
            backup = self.path.with_name(f"garage.invalid-{time.time_ns()}.json")
            try:
                self.path.replace(backup)
                try:
                    save_profile(self.path, self.profile, self.catalog)
                except OSError:
                    if not self.path.exists():
                        backup.replace(self.path)
                    raise
            except OSError as exc:
                self.message = f"Recovery failed: {exc}"
                return
            self.error = ""
            self.recovering = False
            self.message = "Garage recovered. Previous save backed up."
            return
        updated = copy.deepcopy(self.profile)
        try:
            if self.focus == 0:
                if self.spec.id not in updated.builds:
                    updated.buy_car(self.spec)
                else:
                    updated.active = self.spec.id
                message = "Car equipped"
            elif self.focus == 1:
                self.focus = 2
                return
            elif self.spec.id not in updated.builds:
                raise ValueError("Buy this car first")
            elif self.category == 3:
                updated.upgrade(self.spec.id, self.option)
                message = "Upgrade installed"
            else:
                setattr(
                    updated.builds[self.spec.id],
                    ("paint", "wheels", "decal")[self.category],
                    self.option,
                )
                message = "Appearance saved"
            save_profile(self.path, updated, self.catalog)
        except (OSError, ValueError) as exc:
            self.message = str(exc)
            return
        self.profile = updated
        self.message = message
        if self.focus == 0:
            self.focus = 1
            self.sync_option()

    def key(self, key):
        if key == pygame.K_r and self.error:
            self.recovering = True
            self.message = "Recover garage? Enter to back up the invalid save."
        elif key == pygame.K_TAB:
            self.focus = (self.focus + 1) % 3
            self.sync_option()
        elif key in (pygame.K_UP, pygame.K_w, pygame.K_LEFT, pygame.K_a):
            self.move(-1)
        elif key in (pygame.K_DOWN, pygame.K_s, pygame.K_RIGHT, pygame.K_d):
            self.move(1)
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            self.commit()

    def click(self, x, y):
        if 48 <= x <= 395 and 143 <= y < 389:
            self.index = min(len(self.catalog) - 1, self.first_visible + int((y - 143) // 82))
            self.focus = 0
            self.sync_option()
            self.message = self.error
        elif 435 <= x <= 1230 and 426 <= y < 478:
            self.category = min(3, int((x - 435) // 199))
            self.focus = 1
            self.sync_option()
        elif 435 <= x <= 1230 and 490 <= y < 600:
            self.option = min(
                len(OPTIONS[self.category]) - 1,
                int((x - 435) / (795 / len(OPTIONS[self.category]))),
            )
            self.focus = 2
            self.message = self.error
        elif 950 <= x <= 1230 and 620 <= y <= 679:
            self.commit()

    def action_label(self):
        if self.error:
            return "Confirm recovery" if self.recovering else "Recover garage"
        if self.focus == 0:
            if self.spec.id == self.profile.active:
                return "Customize"
            return "Equip car" if self.spec.id in self.profile.builds else "Buy car"
        if self.focus == 1:
            return "Select option"
        return "Install upgrade" if self.category == 3 else "Apply"

    def vehicle_image(self):
        appearance = self.preview().appearance(self.spec)
        key = (appearance, round(self.angle, 3))
        if key != self.preview_key:
            image = pygame.Surface((800, 500), pygame.SRCALPHA)
            forward = Vector2(1, 0).rotate_rad(self.angle)
            side = Vector2(-forward.y, forward.x)
            faces = []
            for color, vertices in body_mesh(appearance):
                points = []
                depths = []
                for x, y, z in vertices:
                    p = forward * x + side * y
                    points.append(
                        (
                            400 + (0.90 * p.x - 0.65 * p.y) * 9,
                            270 + (0.42 * p.x + 0.55 * p.y - z) * 9,
                        )
                    )
                    depths.append(p.x + p.y + z * 0.8)
                faces.append((sum(depths) / len(depths), color, points))
            for _, color, points in sorted(faces, key=lambda item: item[0]):
                pygame.draw.polygon(image, color, points)
            image = image.subsurface(image.get_bounding_rect()).copy()
            scale = min(700 / image.get_width(), 225 / image.get_height())
            size = (
                max(1, round(image.get_width() * scale)),
                max(1, round(image.get_height() * scale)),
            )
            self.preview_image = pygame.transform.smoothscale(image, size)
            self.preview_key = key
        return self.preview_image

    def draw(self, canvas, label, gpu=False):
        canvas.fill(d.CHARCOAL)
        label("Garage", 64, d.WHITE, (48, 32))
        label(f"{self.profile.credits} CR", 42, d.ORANGE, (1230, 37), "topright")
        label(f"{self.profile.finishes} circuits finished", 22, d.MUTED, (1230, 87), "topright")
        pygame.draw.line(canvas, d.LINE, (48, 119), (1230, 119), 2)
        for row, spec in enumerate(self.catalog[self.first_visible : self.first_visible + 3]):
            i = self.first_visible + row
            y = 143 + row * 82
            selected = i == self.index
            if selected:
                pygame.draw.rect(canvas, d.PANEL, (48, y, 347, 74))
                pygame.draw.rect(canvas, d.ORANGE, (48, y, 4 if self.focus == 0 else 2, 74))
            label(spec.name, 32, d.WHITE if selected else d.MUTED, (63, y + 3))
            if spec.id == self.profile.active:
                status = "Equipped"
            elif spec.id in self.profile.builds:
                status = "Owned"
            elif self.profile.finishes < spec.finishes:
                status = f"Finish {spec.finishes} {'circuit' if spec.finishes == 1 else 'circuits'}"
            else:
                status = f"{spec.cost} CR  /  " + (
                    "Ready" if self.profile.credits >= spec.cost else "Locked"
                )
            label(status, 22, d.MUTED, (64, y + 42))
        if self.spec.id not in self.profile.builds:
            progress = min(self.profile.credits, self.spec.cost)
            label(f"{progress} / {self.spec.cost} CR", 22, d.ORANGE, (48, 380))
        label(f"{self.index + 1} / {len(self.catalog)}", 18, d.MUTED, (395, 386), "topright")
        tune = self.build.tune(self.spec)
        stats = (
            ("Acceleration", tune.acceleration, 360),
            ("Top speed", tune.top_speed * 0.1 * 3.6, 400),
            ("Handling", tune.handling, 2),
            ("Braking", tune.braking, 500),
            ("Grip", tune.grip, 13),
        )
        for i, (name, value, maximum) in enumerate(stats):
            y = 411 + i * 46
            label(name, 22, d.MUTED, (48, y))
            display = f"{value:.1f} km/h" if name == "Top speed" else f"{value:.1f}"
            label(display, 22, d.WHITE, (395, y), "topright")
            pygame.draw.rect(canvas, d.LINE, (48, y + 27, 347, 5))
            pygame.draw.rect(
                canvas, d.ORANGE, (48, y + 27, min(347, round(347 * value / maximum)), 5)
            )

        stage = pygame.Rect(435, 143, 795, 270)
        canvas.set_clip(stage)
        canvas.fill(d.PANEL, stage)
        for x in range(250, 1450, 60):
            pygame.draw.line(canvas, d.LINE, (x, 413), (x + 260, 143), 1)
        for y in range(280, 430, 32):
            pygame.draw.line(canvas, d.LINE, (435, y), (1230, y), 1)
        if not gpu:
            image = self.vehicle_image()
            canvas.blit(image, image.get_rect(center=(832, 284)))
        canvas.set_clip(None)
        pygame.draw.rect(canvas, d.LINE, stage, 1)
        label(self.spec.class_name, 22, d.WHITE, (450, 150))
        for i, name in enumerate(CATEGORIES):
            x = 435 + i * 199
            active = i == self.category
            if active:
                pygame.draw.rect(canvas, d.PANEL, (x, 426, 194, 52))
                pygame.draw.rect(canvas, d.ORANGE, (x, 475, 194, 3 if self.focus == 1 else 2))
            label(name, 26, d.WHITE if active else d.MUTED, (x + 12, 436))
        for i, name in enumerate(OPTIONS[self.category]):
            width = 795 / len(OPTIONS[self.category])
            x = round(435 + i * width)
            active = i == self.option
            if active:
                pygame.draw.rect(canvas, d.PANEL, (x, 490, round(width) - 5, 100))
                pygame.draw.rect(
                    canvas, d.ORANGE, (x, 490, round(width) - 5, 3 if self.focus == 2 else 1)
                )
            if self.category == 0:
                pygame.draw.rect(canvas, PAINTS[i], (x + 12, 503, 38, 22))
            label(name, 22, d.WHITE if active else d.MUTED, (x + 12, 532))
            if self.category == 3:
                level = self.build.levels[i]
                cost = "MAX" if level == MAX_LEVEL else f"{UPGRADE_COSTS[level]} CR"
                label(f"Lv {level}  {cost}", 18, d.ORANGE, (x + 12, 562))
        label(self.message, 22, d.ORANGE, (435, 597))
        label("Tab  Focus     Q / E  Rotate     Esc  Back", 22, d.MUTED, (48, 674))
        pygame.draw.rect(canvas, d.ORANGE, (950, 625, 280, 54))
        label(self.action_label(), 26, d.CHARCOAL, (1090, 652), "center")
