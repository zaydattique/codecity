"""Locally synthesized interface and engine sounds."""

import math
from array import array

import pygame


class Audio:
    def __init__(self, volume: int):
        self.available = False
        self.engine = None
        self.channel = None
        self.click = None
        self.volume = volume / 100
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            frequency, _, channels = pygame.mixer.get_init()
            if channels != 1:
                return
            self.click = self._tone(frequency, 520, 0.075)
            self.engine = self._tone(frequency, 76, 0.12, loop=True)
            self.channel = pygame.mixer.Channel(0)
            self.available = True
        except pygame.error:
            pass

    @staticmethod
    def _tone(rate: int, pitch: int, duration: float, loop: bool = False) -> pygame.mixer.Sound:
        samples = array("h")
        count = int(rate * duration)
        for i in range(count):
            phase = 2 * math.pi * pitch * i / rate
            envelope = 1 if loop else max(0, 1 - i / count) ** 2
            value = (math.sin(phase) + 0.24 * math.sin(phase * 2)) * envelope
            samples.append(int(4200 * value))
        return pygame.mixer.Sound(buffer=samples)

    def set_volume(self, volume: int) -> None:
        self.volume = volume / 100

    def select(self) -> None:
        if self.available:
            self.click.set_volume(self.volume)
            self.click.play()

    def update_engine(self, speed: float, active: bool) -> None:
        if not self.available:
            return
        if active and self.volume > 0:
            if not self.channel.get_busy():
                self.channel.play(self.engine, loops=-1)
            self.channel.set_volume(self.volume * min(0.65, 0.08 + speed / 850))
        else:
            self.channel.stop()
