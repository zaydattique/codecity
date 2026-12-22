"""City career event selection."""

import pygame

from gullyshift import design as d
from gullyshift.career import MEDALS, gold_times, reward_hint
from gullyshift.session import MODE_IDS, MODES

CITIES = (
    ("Lahore", "canal_ring"),
    ("Karachi", "karachi_seafront"),
    ("Islamabad", "islamabad_margalla"),
    ("Murree", "murree_hill"),
    ("Drift Practice", "ring_express"),
)


class CareerScreen:
    def __init__(self, tracks, profile):
        self.tracks = tracks
        self.profile = profile
        self.city = self.mode = self.focus = 0

    @property
    def track_id(self):
        return CITIES[self.city][1]

    @property
    def mode_id(self):
        return MODE_IDS[1 if self.city == 4 else self.mode]

    def selection(self):
        return next(i for i, t in enumerate(self.tracks) if t.id == self.track_id), MODE_IDS.index(
            self.mode_id
        )

    def key(self, key):
        if key == pygame.K_TAB:
            self.focus = 1 - self.focus
        elif key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
            delta = -1 if key in (pygame.K_UP, pygame.K_w) else 1
            if self.focus == 0:
                self.city = (self.city + delta) % len(CITIES)
            elif self.city != 4:
                self.mode = (self.mode + delta) % len(MODES)
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.focus == 0:
                self.focus = 1
            else:
                return True
        return False

    def click(self, x, y):
        if 48 <= x < 530 and 165 <= y < 465:
            self.city = min(4, int((y - 165) // 60))
            self.focus = 0
        elif 570 <= x < 1230 and 165 <= y < 345:
            if self.city != 4:
                self.mode = min(2, int((y - 165) // 60))
            self.focus = 1
        elif 950 <= x <= 1230 and 625 <= y <= 679:
            return True
        return False

    def draw(self, canvas, label):
        canvas.fill(d.CHARCOAL)
        label("Career", 64, d.WHITE, (48, 32))
        label(f"{self.profile.credits} CR", 32, d.ORANGE, (1230, 51), "topright")
        pygame.draw.line(canvas, d.LINE, (48, 119), (1230, 119), 2)
        label("City", 26, d.MUTED, (48, 130))
        label("Event", 26, d.MUTED, (570, 130))
        for i, (name, _) in enumerate(CITIES):
            y = 165 + i * 60
            if i == self.city:
                pygame.draw.rect(canvas, d.PANEL, (48, y, 482, 55))
                pygame.draw.rect(canvas, d.ORANGE, (48, y, 4, 55))
            label(name, 32, d.WHITE if i == self.city else d.MUTED, (64, y + 9))
        modes = (MODES[1],) if self.city == 4 else MODES
        for i, name in enumerate(modes):
            mode = "drift" if self.city == 4 else MODE_IDS[i]
            y = 165 + i * 60
            selected = mode == self.mode_id
            if selected:
                pygame.draw.rect(canvas, d.PANEL, (570, y, 660, 55))
                pygame.draw.rect(canvas, d.ORANGE, (570, y, 4, 55))
            label(name, 32, d.WHITE if selected else d.MUTED, (586, y + 9))
            medal = self.profile.medals.get(f"{self.track_id}/{mode}", 0)
            label(MEDALS[medal], 26, d.ORANGE if medal else d.MUTED, (1210, y + 14), "topright")
        pygame.draw.rect(canvas, d.PANEL, (48, 485, 1182, 112))
        label(reward_hint(self.mode_id), 26, d.WHITE, (64, 499))
        detail = (
            f"Gold  {gold_times()[self.track_id]:.1f}s"
            if self.mode_id == "time_trial"
            else "First medal  +150 CR"
        )
        label(detail, 22, d.ORANGE, (64, 540))
        label("Tab  Focus     Arrows  Select     Esc  Back", 22, d.MUTED, (48, 674))
        pygame.draw.rect(canvas, d.ORANGE, (950, 625, 280, 54))
        label("Start race", 26, d.CHARCOAL, (1090, 652), "center")
