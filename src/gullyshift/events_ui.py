"""Event selection and per-track records."""

import pygame

from gullyshift import design as d
from gullyshift.career import gold_times, reward_hint
from gullyshift.race import format_time
from gullyshift.session import DIFFICULTIES, MODE_IDS, MODES


class EventScreen:
    def __init__(self, tracks, mode=0, track=0, records=False, difficulty=1):
        self.tracks = tracks
        self.mode = min(mode, 2) if records else mode
        self.track = track
        self.focus = 0
        self.records = records
        self.difficulty = difficulty

    def key(self, key):
        if (
            not self.records
            and self.mode == 0
            and key in (pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET)
        ):
            self.difficulty = (self.difficulty + (1 if key == pygame.K_RIGHTBRACKET else -1)) % 3
        elif key == pygame.K_TAB:
            self.focus = 1 - self.focus
        elif key in (pygame.K_UP, pygame.K_w, pygame.K_LEFT, pygame.K_a):
            self.move(-1)
        elif key in (pygame.K_DOWN, pygame.K_s, pygame.K_RIGHT, pygame.K_d):
            self.move(1)
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.focus == 0:
                self.focus = 1
            else:
                return True
        return False

    def move(self, amount):
        if self.focus == 0:
            self.mode = (self.mode + amount) % (len(MODES) + int(not self.records))
        else:
            self.track = (self.track + amount) % len(self.tracks)

    def click(self, x, y):
        if 48 <= x <= 545 and 175 <= y < 421:
            self.mode = min(2 if self.records else 3, int((y - 175) // 61))
            self.focus = 0
        elif 575 <= x <= 1230 and 175 <= y < 421:
            index = (self.track // 3) * 3 + min(2, int((y - 175) // 82))
            if index < len(self.tracks):
                self.track = index
                self.focus = 1
        elif len(self.tracks) > 3 and 1080 <= x <= 1230 and 125 <= y < 170:
            page = (self.track // 3 + (1 if x > 1155 else -1)) % ((len(self.tracks) + 2) // 3)
            self.track = page * 3
            self.focus = 1
        elif not self.records and self.mode == 0 and 435 <= x <= 1230 and 552 <= y < 603:
            self.difficulty = (self.difficulty + (1 if x >= 850 else -1)) % 3
        elif 950 <= x <= 1230 and 625 <= y <= 679:
            return True
        return False

    def draw(self, canvas, label, entries=None):
        canvas.fill(d.CHARCOAL)
        label("Records" if self.records else "Play", 64, d.WHITE, (48, 32))
        pygame.draw.line(canvas, d.LINE, (48, 119), (1230, 119), 2)
        label("Mode", 26, d.MUTED, (48, 136))
        label("Track", 26, d.MUTED, (575, 136))
        modes = MODES if self.records else (*MODES, "Local Race")
        for i, mode in enumerate(modes):
            y = 175 + i * 61
            if i == self.mode:
                pygame.draw.rect(canvas, d.PANEL, (48, y, 497, 55))
                pygame.draw.rect(canvas, d.ORANGE, (48, y, 4 if self.focus == 0 else 2, 55))
            label(mode, 32, d.WHITE if i == self.mode else d.MUTED, (64, y + 8))
        first = (self.track // 3) * 3
        if len(self.tracks) > 3:
            label(
                f"<  {self.track // 3 + 1} / {(len(self.tracks) + 2) // 3}  >",
                22,
                d.ORANGE,
                (1230, 136),
                "topright",
            )
        for i, track in enumerate(self.tracks[first : first + 3]):
            y = 175 + i * 82
            if first + i == self.track:
                pygame.draw.rect(canvas, d.PANEL, (575, y, 655, 74))
                pygame.draw.rect(canvas, d.ORANGE, (575, y, 4 if self.focus == 1 else 2, 55))
            label(track.name, 32, d.WHITE if first + i == self.track else d.MUTED, (591, y + 16))

        stage = pygame.Rect(48, 440, 1182, 163)
        pygame.draw.rect(canvas, d.PANEL, stage)
        track = self.tracks[self.track]
        points = track.path
        low = VectorMin(points)
        high = VectorMax(points)
        scale = min(310 / max(1, high[0] - low[0]), 135 / max(1, high[1] - low[1]))
        center = ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2)
        mapped = [
            (round(220 + (p.x - center[0]) * scale), round(521 + (p.y - center[1]) * scale))
            for p in points
        ]
        pygame.draw.lines(canvas, d.LINE, True, mapped, 10)
        pygame.draw.lines(canvas, d.ORANGE, True, mapped, 3)
        if self.records:
            record = (entries or {}).get(f"{track.id}/{MODE_IDS[self.mode]}", {})
            if not record:
                label("No records yet", 32, d.MUTED, (435, 490))
            else:
                fields = (
                    [("Best lap", format_time(record["best_lap"]))] if "best_lap" in record else []
                )
                if "best_time" in record:
                    fields.append(("Best time", format_time(record["best_time"])))
                if "best_drift" in record:
                    fields.append(("Best drift", str(record["best_drift"])))
                if "best_rank" in record:
                    fields.append(("Best rank", str(record["best_rank"])))
                for i, (name, value) in enumerate(fields):
                    x = 435 + (i % 2) * 390
                    y = 449 + (i // 2) * 66
                    label(name, 22, d.MUTED, (x, y))
                    label(value, 32, d.WHITE, (x, y + 23))
        else:
            rules = (
                "3 laps  /  3 rivals",
                "90 seconds  /  Highest drift score",
                "1 lap  /  Best time",
                "3 laps  /  2 players",
            )
            label(rules[self.mode], 32, d.WHITE, (435, 449))
            label(
                reward_hint(MODE_IDS[self.mode]) if self.mode < 3 else reward_hint("local"),
                22,
                d.MUTED,
                (435, 492),
            )
            if self.mode == 0:
                label(
                    f"[  {DIFFICULTIES[self.difficulty]}  ]  Difficulty", 26, d.ORANGE, (435, 540)
                )
            elif self.mode == 2 and track.id in gold_times():
                label(f"Gold  {gold_times()[track.id]:.1f}s", 26, d.ORANGE, (435, 540))
        label("Tab  Focus     Arrows  Select     Esc  Back", 22, d.MUTED, (48, 674))
        if not self.records:
            pygame.draw.rect(canvas, d.ORANGE, (950, 625, 280, 54))
            label("Start race", 26, d.CHARCOAL, (1090, 652), "center")


def VectorMin(points):
    return min(p.x for p in points), min(p.y for p in points)


def VectorMax(points):
    return max(p.x for p in points), max(p.y for p in points)
