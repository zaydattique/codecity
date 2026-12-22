"""Bounded, locally synthesized engine, tyre, impact and rain audio."""

import math
import random
from array import array

import pygame


class Audio:
    def __init__(self, volume: int):
        self.available = False
        self.volume = volume / 100
        self.engines = []
        self.channels = []
        self.buckets = [-1, -1]
        self.cooldown = 0
        self.boosting = [False, False]
        self.last_gears = [0, 0]
        self.voice_levels = [0.0, 0.0]
        self.tyre_level = 0.0
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            rate, sample_format, channels = pygame.mixer.get_init()
            if sample_format != -16 or channels not in (1, 2):
                return
            pygame.mixer.set_num_channels(max(20, pygame.mixer.get_num_channels()))
            pygame.mixer.set_reserved(20)
            self.channels = [pygame.mixer.Channel(i) for i in range(20)]
            self.click = self._tone(rate, channels, 520, 0.075)
            self.engines = [
                [
                    self._engine(rate, channels, pitch, family)
                    for pitch in (42, 62, 85, 115, 150, 195)
                ]
                for family in range(4)
            ]
            self.tyres = self._squeal(rate, channels)
            self.rain = self._noise(rate, channels, 0.5, "rain")
            self.impact = self._noise(rate, channels, 0.22, "impact")
            self.heavy_impact = self._thump(rate, channels)
            self.scrape = self._noise(rate, channels, 0.35, "tyres")
            self.wind = self._noise(rate, channels, 0.5, "rain")
            self.scrape_level = 0.0
            self.families = [-1, -1]
            self.boost = self._tone(rate, channels, 220, 0.19)
            self.shift = self._thump(rate, channels)
            self.available = True
        except pygame.error:
            pass

    @staticmethod
    def _engine(rate, channels, pitch, family=0):
        # A periodic firing waveform with low harmonics and exhaust pulses.
        count = round(rate * 0.25)
        cycles = round(pitch * count / rate * (0.75, 1.0, 1.5, 1.5)[family])
        samples = array("h")
        for i in range(count):
            phase = math.tau * cycles * i / count
            value = int(
                4400
                * (
                    0.48 * math.sin(phase)
                    + (0.20 + family * 0.032) * math.sin(2 * phase + 0.4)
                    + 0.15 * math.sin(3 * phase + 0.8)
                    + (0.09 + family * 0.02) * math.sin((5 + family) * phase)
                    + 0.08 * math.sin(phase * 0.5 * 2) * math.sin(phase * 3)
                )
            )
            samples.extend([value] * channels)
        return pygame.mixer.Sound(buffer=samples)

    @staticmethod
    def _thump(rate, channels):
        samples = array("h")
        rng = random.Random(83)
        count = round(rate * 0.5)
        for i in range(count):
            t = i / rate
            envelope = min(1, t * 500) * math.exp(-t * 12)
            signal = (
                math.sin(math.tau * (70 * t - 35 * t * t)) * 0.7
                + rng.uniform(-1, 1) * math.exp(-t * 55) * 0.3
            )
            samples.extend([int(9000 * signal * envelope)] * channels)
        return pygame.mixer.Sound(buffer=samples)

    @staticmethod
    def _tone(rate, channels, pitch, duration, loop=False):
        samples = array("h")
        count = int(rate * duration)
        cycles = round(pitch * count / rate) if loop else pitch * count / rate
        for i in range(count):
            phase = math.tau * cycles * i / count
            envelope = 1 if loop else (1 - i / count) ** 2
            value = int(3500 * (math.sin(phase) + 0.24 * math.sin(phase * 2)) * envelope)
            samples.extend([value] * channels)
        return pygame.mixer.Sound(buffer=samples)

    @staticmethod
    def _squeal(rate, channels):
        # Tonal friction with band-limited turbulence, looped without white hiss.
        samples = array("h")
        count = round(rate * 0.6)
        for i in range(count):
            t = math.tau * i / count
            bend = 2.9 * math.sin(3 * t) + 1.2 * math.sin(7 * t)
            # Periodic narrow-band oscillators: rubber stick-slip, not broadband hiss.
            phase = 415 * t + bend
            chatter = 0.74 + 0.26 * math.sin(11 * t + math.sin(2 * t))
            value = int(
                3300
                * chatter
                * (
                    0.53 * math.sin(phase)
                    + 0.24 * math.sin(522 * t - bend)
                    + 0.14 * math.sin(668 * t + 2 * bend)
                    + 0.09 * math.sin(2 * phase)
                )
            )
            samples.extend([value] * channels)
        return pygame.mixer.Sound(buffer=samples)

    @staticmethod
    def _noise(rate, channels, duration, kind):
        rng = random.Random(52)
        samples = array("h")
        smooth = 0
        count = int(rate * duration)
        for i in range(count):
            white = rng.uniform(-1, 1)
            smooth = smooth * 0.78 + white * 0.22
            envelope = (1 - i / count) ** 2 if kind == "impact" else 1
            signal = (white - smooth) * 0.55 if kind == "tyres" else smooth
            value = int(signal * 5200 * envelope)
            samples.extend([value] * channels)
        if kind != "impact":
            # Match the last few milliseconds to the start, without adding silence.
            fade = min(count // 4, round(rate * 0.025))
            for i in range(fade):
                mix = i / max(1, fade - 1)
                for c in range(channels):
                    j = (count - fade + i) * channels + c
                    first = c
                    samples[j] = round(samples[j] * (1 - mix) + samples[first] * mix)
        return pygame.mixer.Sound(buffer=samples)

    def set_volume(self, volume):
        self.volume = volume / 100

    def select(self):
        if self.available:
            self.click.set_volume(self.volume)
            self.click.play()

    def update_game(self, cars, active, rain=False, dt=1 / 60):
        if not self.available:
            return
        self.cooldown = max(0, self.cooldown - dt)
        pitches = (42, 62, 85, 115, 150, 195)
        for i in range(2):
            car = cars[i] if i < len(cars) else None
            if car and car.impact_event > 1.5:
                if self.volume and self.cooldown == 0:
                    self.channels[12].play(
                        self.heavy_impact if car.impact_event >= 8 else self.impact
                    )
                    self.channels[12].set_volume(
                        self.volume * min(0.9, 0.25 + car.impact_event / 24)
                    )
                    self.cooldown = 0.25
                car.impact_event = 0
            bank = self.channels[i * 6 : i * 6 + 6]
            if not active or not car or self.volume == 0:
                for channel in bank:
                    channel.stop()
                self.boosting[i] = False
                self.last_gears[i] = 0
                continue
            family = (
                3 if car.vehicle.engine_layout == "v" else {3: 0, 4: 1, 6: 2}[car.vehicle.cylinders]
            )
            if self.families[i] != family:
                for channel in bank:
                    channel.stop()
                self.families[i] = family
            frequency = max(pitches[0], min(pitches[-1], car.rpm / 60 * 2))
            lower = max(n for n, pitch in enumerate(pitches) if pitch <= frequency)
            upper = min(lower + 1, len(pitches) - 1)
            fraction = (frequency - pitches[lower]) / max(1, pitches[upper] - pitches[lower])
            speed = car.velocity.length()
            target = 0.11 + 0.18 * car.throttle_load + min(0.04, speed / 5000)
            self.voice_levels[i] += (target - self.voice_levels[i]) * (1 - math.exp(-dt / 0.08))
            level = self.volume * self.voice_levels[i] / (1 + 0.35 * (len(cars) - 1))
            for n, channel in enumerate(bank):
                weight = (1 - fraction if n == lower else 0) + (fraction if n == upper else 0)
                if weight > 0:
                    if not channel.get_busy():
                        channel.play(self.engines[family][n], loops=-1)
                    channel.set_volume(level * weight)
                else:
                    channel.stop()
            if car.boosting and not self.boosting[i]:
                self.channels[15].play(self.boost)
                self.channels[15].set_volume(self.volume * 0.3)
            self.boosting[i] = car.boosting
            if self.last_gears[i] and self.last_gears[i] != car.gear:
                self.channels[19].play(self.shift)
                self.channels[19].set_volume(self.volume * 0.075)
            self.last_gears[i] = car.gear
        tyre, ambience, surface = (self.channels[13], self.channels[14], self.channels[16])
        slip = max((abs(c.slip_angle) for c in cars if c), default=0) if active else 0
        target = min(1, max(0, (slip - 0.07) * 4))
        self.tyre_level += (target - self.tyre_level) * (1 - math.exp(-dt / 0.12))
        grass = active and any(c and c.surface == "grass" for c in cars)
        for channel, enabled, sound, volume in (
            (tyre, active and self.tyre_level > 0.005, self.tyres, self.tyre_level * 0.22),
            (ambience, active and rain, self.rain, 0.12),
            (surface, grass, self.rain, 0.20),
        ):
            if enabled and self.volume:
                if not channel.get_busy():
                    channel.play(sound, loops=-1)
                channel.set_volume(self.volume * volume)
            else:
                channel.stop()
        scrape = max((c.scrape_event for c in cars if c), default=0)
        for car in cars:
            if car:
                car.scrape_event = 0
        self.scrape_level += (min(1, scrape / 15) - self.scrape_level) * (1 - math.exp(-dt / 0.09))
        speed = max((c.velocity.length() for c in cars if c), default=0)
        for channel, sound, level in (
            (self.channels[17], self.scrape, self.scrape_level * 0.25),
            (self.channels[18], self.wind, min(0.10, speed / 4000)),
        ):
            if active and self.volume and level > 0.005:
                if not channel.get_busy():
                    channel.play(sound, loops=-1)
                channel.set_volume(self.volume * level)
            else:
                channel.stop()
        if not active:
            self.channels[15].stop()
            self.channels[19].stop()
            self.channels[12].stop()

    def update_engine(self, speed, active):
        # Kept for callers that only need to silence audio.
        if not active:
            self.update_game([], False)
