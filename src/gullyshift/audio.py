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
        self.voice_levels = [0.0, 0.0]
        self.tyre_level = 0.0
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            rate, sample_format, channels = pygame.mixer.get_init()
            if sample_format != -16 or channels not in (1, 2):
                return
            pygame.mixer.set_num_channels(max(8, pygame.mixer.get_num_channels()))
            pygame.mixer.set_reserved(6)
            self.channels = [pygame.mixer.Channel(i) for i in range(6)]
            self.click = self._tone(rate, channels, 520, 0.075)
            self.engines = [
                self._engine(rate, channels, pitch) for pitch in (42, 62, 85, 115, 150, 195)
            ]
            self.tyres = self._squeal(rate, channels)
            self.rain = self._noise(rate, channels, 0.5, "rain")
            self.impact = self._noise(rate, channels, 0.22, "impact")
            self.boost = self._tone(rate, channels, 220, 0.19)
            self.available = True
        except pygame.error:
            pass

    @staticmethod
    def _engine(rate, channels, pitch):
        # A periodic firing waveform with low harmonics and exhaust pulses.
        count = round(rate * 0.25)
        cycles = round(pitch * count / rate)
        samples = array("h")
        for i in range(count):
            phase = math.tau * cycles * i / count
            value = int(
                4400
                * (
                    0.63 * math.sin(phase)
                    + 0.27 * math.sin(2 * phase + 0.4)
                    + 0.15 * math.sin(3 * phase + 0.8)
                    + 0.09 * math.sin(5 * phase)
                )
            )
            samples.extend([value] * channels)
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
        rng = random.Random(17)
        samples = array("h")
        count = round(rate * 0.4)
        low = 0.0
        for i in range(count):
            t = math.tau * i / count
            low = low * 0.90 + rng.uniform(-1, 1) * 0.10
            phase = 320 * t + 1.8 * math.sin(3 * t) + 0.7 * math.sin(7 * t)
            value = int(3400 * (0.65 * math.sin(phase) + 0.18 * math.sin(2 * phase) + low))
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
        for i in range(2):
            channel = self.channels[i]
            car = cars[i] if i < len(cars) else None
            if car and car.impact_event > 1.5:
                if self.volume and self.cooldown == 0:
                    self.channels[2].play(self.impact)
                    self.channels[2].set_volume(
                        self.volume * min(0.9, 0.25 + car.impact_event / 24)
                    )
                    self.cooldown = 0.25
                car.impact_event = 0
            if not active or not car or self.volume == 0:
                channel.stop()
                self.buckets[i] = -1
                self.boosting[i] = False
                continue
            speed = car.velocity.length()
            # Follow engine RPM and load, including shifts, rather than road speed.
            frequency = max(42, car.rpm / 60 * 2)
            pitches = (42, 62, 85, 115, 150, 195)
            bucket = min(range(len(pitches)), key=lambda n: abs(pitches[n] - frequency))
            if self.buckets[i] != bucket or not channel.get_busy():
                channel.play(self.engines[bucket], loops=-1)
                self.buckets[i] = bucket
            ratio = max(0.75, min(1.25, frequency / pitches[bucket]))
            # SDL_mixer has no pitch control. The closest sampled firing band is used.
            load = min(1, speed / 180)
            target = (0.13 + 0.19 * load) * min(1, ratio)
            blend = 1 - math.exp(-dt / 0.08)
            self.voice_levels[i] += (target - self.voice_levels[i]) * blend
            channel.set_volume(self.volume * self.voice_levels[i] / (1 + 0.35 * (len(cars) - 1)))
            if car.boosting and not self.boosting[i]:
                self.channels[5].play(self.boost)
                self.channels[5].set_volume(self.volume * 0.3)
            self.boosting[i] = car.boosting
        tyres, ambience = self.channels[3:5]
        for channel, enabled, sound, volume in (
            (tyres, active and any(c and c.sliding for c in cars), self.tyres, 0.16),
            (ambience, active and rain, self.rain, 0.12),
        ):
            if enabled and self.volume:
                if not channel.get_busy():
                    channel.play(sound, loops=-1)
                channel.set_volume(self.volume * volume)
            else:
                channel.stop()
        if not active:
            self.channels[5].stop()

    def update_engine(self, speed, active):
        # Kept for callers that only need to silence audio.
        if not active:
            self.update_game([], False)
