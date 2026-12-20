"""Two independent race clocks and shared vehicle contact for local racing."""

from gullyshift.physics import Input
from gullyshift.race import Race
from gullyshift.session import Session, resolve_contact


class LocalSession:
    mode = "local"

    def __init__(self, track, first, second, wet=False):
        self.cars = (first, second)
        self.races = (Race(track), Race(track))
        self.race = self.races[0]
        self.track = track
        self.wet = wet
        self.order = []

    @property
    def finished(self):
        return all(r.finished for r in self.races)

    @property
    def vehicles(self):
        return [self.cars[1]]

    def step(self, first, dt, second=None):
        second = second or Input()
        if self.finished or any(r.countdown > 0 for r in self.races):
            return
        previous = [car.position.copy() for car in self.cars]
        for car, race, controls in zip(self.cars, self.races, (first, second), strict=True):
            if not race.finished:
                car.step(controls, self.track, dt, self.wet)
        if not any(r.finished for r in self.races):
            resolve_contact(*self.cars, *previous, dt)
        newly_finished = []
        for i, (car, race) in enumerate(zip(self.cars, self.races, strict=True)):
            if not race.finished:
                race.step(previous[i], car, dt)
                if race.finished:
                    if not race.dnf:
                        newly_finished.append(i)
                    car.velocity *= 0
                    car.boosting = False
                    car.sliding = False
        # A simultaneous finish on the same physics tick is a draw.
        if len(newly_finished) == 2:
            self.order.append(tuple(newly_finished))
        elif newly_finished:
            self.order.append(newly_finished[0])

    def live_place(self, player):
        if self.races[player].finished:
            return self.place(player)
        if any(r.finished for r in self.races):
            return 2
        progress = [
            Session.progress(self, race, car)
            for race, car in zip(self.races, self.cars, strict=True)
        ]
        return 1 if progress[player] >= progress[1 - player] else 2

    def place(self, player):
        if self.races[player].dnf:
            return None
        for i, item in enumerate(self.order):
            if item == player:
                return i + 1
            if isinstance(item, tuple) and player in item:
                return i + 1
        return None
