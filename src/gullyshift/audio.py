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
                self._tone(rate, channels, pitch, 0.15, True) for pitch in (60, 78, 96, 120, 148)
            ]
            self.tyres = self._noise(rate, channels, 0.18, "tyres")
            self.rain = self._noise(rate, channels, 0.5, "rain")
            self.impact = self._noise(rate, channels, 0.22, "impact")
            self.boost = self._tone(rate, channels, 220, 0.19)
            self.available = True
        except pygame.error:
            pass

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
    def _noise(rate, channels, duration, kind):
        rng = random.Random(52)
        samples = array("h")
        smooth = 0
        count = int(rate * duration)
        for i in range(count):
            white = rng.uniform(-1, 1)
            smooth = smooth * 0.78 + white * 0.22
            envelope = (1 - i / count) ** 2 if kind == "impact" else 1
            signal = white if kind == "tyres" else smooth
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
            if not active or not car or self.volume == 0:
                channel.stop()
                self.buckets[i] = -1
                self.boosting[i] = False
                continue
            speed = car.velocity.length()
            bucket = min(4, int(speed / 45))
            if self.buckets[i] != bucket or not channel.get_busy():
                channel.play(self.engines[bucket], loops=-1)
                self.buckets[i] = bucket
            channel.set_volume(self.volume * (0.09 + speed / 650) / (1 + 0.35 * (len(cars) - 1)))
            if car.boosting and not self.boosting[i]:
                self.channels[5].play(self.boost)
                self.channels[5].set_volume(self.volume * 0.3)
            self.boosting[i] = car.boosting
            if car.impact > 35 and self.cooldown == 0:
                self.channels[2].play(self.impact)
                self.channels[2].set_volume(self.volume * 0.5)
                self.cooldown = 0.3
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
            self.channels[2].stop()
            self.channels[5].stop()

    def update_engine(self, speed, active):
        # Kept for callers that only need to silence audio.
        if not active:
            self.update_game([], False)
