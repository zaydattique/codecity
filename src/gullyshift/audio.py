"""Phase-continuous PCM shared by SDL playback and deterministic recording."""

import math
import random
from array import array

import pygame


class Audio:
    def __init__(self, volume):
        self.available = False
        self.channels = []
        self.set_volume(volume)
        self.engine = self.effects = 1.0
        self.music = 0.0
        self.rate = 22050
        self.stereo = False
        self.phase = [0.0, 0.0, 0.0]
        self.pitch = [0.0, 0.0, 0.0]
        self.load = [0.0, 0.0, 0.0]
        self.gear = [0, 0, 0]
        self.tyre_level = self.scrape_level = self.shift = self.crash = 0.0
        self.whine = self.time = self.air = self.low = self.remainder = 0.0
        self.random = random.Random(7601)
        self.resonance = [0.0] * 3
        self.debris = 0.0
        self.pan = 0.0
        self.capture = None
        self.music_loop = None
        self.idle = True
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=self.rate, size=-16, channels=2, buffer=256)
            self.rate, bits, count = pygame.mixer.get_init()
            if bits != -16 or count not in (1, 2):
                return
            self.stereo = count == 2
            pygame.mixer.set_num_channels(max(8, pygame.mixer.get_num_channels()))
            pygame.mixer.set_reserved(4)
            self.channels = [pygame.mixer.Channel(i) for i in range(4)]
            self.click = pygame.mixer.Sound(
                buffer=self.pcm(
                    array(
                        "h",
                        (
                            int(
                                4100
                                * math.sin(i * math.tau * 550 / self.rate)
                                * math.exp(-70 * i / self.rate)
                            )
                            for i in range(self.rate // 15)
                        ),
                    )
                )
            )
            self.available = True
        except pygame.error:
            return

    def pcm(self, samples):
        if not self.stereo:
            return samples
        result = array("h", [0]) * (2 * len(samples))
        result[::2] = result[1::2] = samples
        return result

    def set_volume(self, volume):
        self.volume = volume / 100

    def configure(self, settings):
        self.set_volume(settings.volume)
        self.engine = settings.engine / 100
        self.effects = settings.effects / 100
        self.music = settings.music / 100

    def select(self):
        if self.available:
            self.channels[2].set_volume(self.volume * self.effects * 0.52)
            self.channels[2].play(self.click)

    def menu(self, on):
        if not self.available:
            return
        ch = self.channels[3]
        if on and self.music and self.volume:
            if not self.music_loop:

                def note(i):
                    t = i / self.rate
                    hz = (55, 82, 73, 65)[int(t * 2) % 4]
                    a = t % 0.5
                    return int(
                        (
                            4800 * math.sin(a * math.tau * hz)
                            + 1800 * math.sin(a * math.tau * hz * 3)
                        )
                        * math.sin(a * math.tau) ** 2
                        * math.exp(-a * 5)
                    )

                self.music_loop = pygame.mixer.Sound(
                    buffer=self.pcm(array("h", (note(i) for i in range(self.rate * 2))))
                )
            if not ch.get_busy():
                ch.play(self.music_loop, loops=-1)
            ch.set_volume(self.volume * self.music)
        else:
            ch.stop()

    def motor(self, i, car, values, volume):
        n = len(values)
        cyl = car.vehicle.cylinders
        v6 = car.vehicle.engine_layout == "v"
        phase = self.phase[i]
        hz = self.pitch[i] or car.rpm * cyl / 120
        ramp = (car.rpm * cyl / 120 - hz) / n
        load = self.load[i]
        attack = (car.throttle_load - load) / n
        if self.gear[i] and self.gear[i] != car.gear:
            self.shift = 0.65
        self.gear[i] = car.gear
        sin = math.sin
        tone = 0.37 if cyl == 3 else 0.22 if cyl == 4 else 0.11 if v6 else 0.18
        scale = volume * (0.56 if car.shift_time > 0 else 1.0) * (1.18 if car.boosting else 1.0)
        resonance = self.resonance[i]
        cutoff = (0.14 if cyl == 3 else 0.19 if cyl == 4 else 0.23) + 0.11 * car.throttle_load
        limiter = 1 - 0.56 * max(0, min(1, (car.rpm - 6560) / 220))
        for j in range(n):
            hz += ramp
            load += attack
            phase += math.tau * hz / self.rate
            crank = phase / cyl
            pulse = phase + tone * sin(crank * 2) + 0.036 * sin(crank)
            exhaust = (
                sin(pulse)
                + (0.32 + 0.26 * load) * sin(2 * pulse + 0.57)
                + 0.23 * sin(3 * pulse + 0.85)
            )
            intake = sin(phase * 4 + 0.7) + 0.65 * sin(phase * (7 if v6 else 5) + 0.35)
            # Low-pass the firing pulses separately from intake harmonics.
            # Crank-order modulation follows load and softens at lift-off.
            resonance += cutoff * (exhaust - resonance)
            exhaust = 0.43 * exhaust + 0.84 * resonance + 0.21 * load * sin(pulse + crank * 2)
            values[j] += (
                scale
                * limiter
                * (
                    (1450 + 2340 * load) * exhaust
                    + (155 + 800 * load) * intake
                    + (1150 - 400 * load) * sin(crank * 2)
                    + 650 * sin(crank)
                )
            )
        self.resonance[i] = resonance
        self.phase[i] = phase % (math.tau * cyl)
        self.pitch[i] = hz
        self.load[i] = load

    def update_game(self, cars, active, rain=False, dt=1 / 60, rivals=()):
        if not self.available:
            return
        self.remainder += min(0.1, max(0, dt)) * self.rate
        n = int(self.remainder + 1e-7)
        self.remainder -= n
        if n <= 0:
            return
        players = [c for c in cars if c]
        impact = max((c.impact_event for c in players), default=0)
        scrape = max((c.scrape_event for c in players), default=0)
        for car in players:
            car.impact_event = car.scrape_event = 0.0
        if (
            not active
            and impact < 1.5
            and not (any(car.damage.totaled for car in players) and self.crash > 0.002)
        ):
            if not self.idle:
                for channel in self.channels[:2]:
                    channel.stop()
            self.idle = True
            self.crash = self.shift = self.tyre_level = self.scrape_level = self.debris = 0.0
            self.gear[:] = [0] * 3
            self.pitch[:] = self.load[:] = self.resonance[:] = [0.0] * 3
            if self.capture:
                self.capture(bytes(n * 2))
            return
        self.idle = False
        if not self.volume and not self.capture:
            for channel in self.channels[:2]:
                channel.stop()
            return
        # Never advance oscillator phase for blocks SDL cannot accept. Keep both
        # buses on the same clock, with one bounded block in reserve.
        if not self.capture:
            if any(ch.get_queue() for ch in self.channels[:2]):
                self.crash = max(self.crash, min(1.0, impact / 14))
                self.scrape_level = max(self.scrape_level, min(1.0, scrape / 11))
                return
            n = max(n, round(self.rate * 0.031))
        motors = [0.0] * n
        rival_bank = None
        if active:
            for i, car in enumerate(cars):
                if car:
                    self.motor(i, car, motors, 1 / len(players))
            if rivals and players:
                source = min(
                    rivals, key=lambda c: c.position.distance_squared_to(players[0].position)
                )
                distance = source.position.distance_to(players[0].position)
                if distance < 240:
                    rival_bank = [0.0] * n
                    self.motor(2, source, rival_bank, 0.42 * (1 - distance / 240) ** 2)
                    listener = players[0]
                    rel = source.position - listener.position
                    side = rel.y * math.cos(listener.heading) - rel.x * math.sin(listener.heading)
                    self.pan += (max(-0.88, min(0.88, side / max(12, distance))) - self.pan) * (
                        1 - math.exp(-dt * 16)
                    )
        slip = max((abs(c.slip_angle) for c in players), default=0.0)
        speed = max((c.speed_kmh for c in players), default=0)
        loose = any(c.surface != "asphalt" for c in players)
        gravel = any(c.surface == "gravel" for c in players)
        self.debris = max(self.debris, min(1, max(0, impact - 6) / 9))
        target = (
            min(1.0, max(0.0, slip - 0.058) * 4.7)
            * min(1.0, speed / 28)
            * (0.22 if loose else 0.8 if rain else 1.0)
        )
        tyre = self.tyre_level
        self.tyre_level += (target - tyre) * (
            1 - math.exp(-dt / (0.062 if target > tyre else 0.24))
        )
        self.scrape_level += (min(1, scrape / 11) - self.scrape_level) * (1 - math.exp(-dt / 0.07))
        self.crash = max(self.crash, min(1.0, impact / 14) if impact > 1.5 else 0.0)
        wind = min(1.0, speed / 130)
        sin = math.sin
        engine = array("h")
        fx = array("h")
        decay = math.exp(-10 / self.rate)
        tail_decay = math.exp(-5 / self.rate)
        for i in range(n):
            self.time += 1 / self.rate
            t = self.time
            noise = self.random.random() * 2 - 1
            self.low += 0.17 * (noise - self.low)
            self.air += 0.035 * (noise - self.air)
            level = tyre + (self.tyre_level - tyre) * i / n
            self.whine += (
                math.tau
                * (568 + 278 * level + speed * 1.32 + 38 * sin(62 * t) + self.low * 28)
                / self.rate
            )
            squeal = level * (
                2550 * sin(self.whine)
                + 1220 * sin(self.whine * 1.071 + 0.5 * sin(33 * t))
                + 745 * sin(self.whine * 2.03)
                + 370 * self.low
            )
            squeal *= 0.86 + 0.12 * sin(self.whine * 0.021) + 0.08 * sin(47 * t)
            contact = self.low * (470 + 1900 * loose) * wind + 1450 * self.air * wind
            if gravel:
                contact += wind * (1000 * sin(670 * t) + 2700 * noise**7)
            elif loose:
                contact += wind * 1650 * self.air
            contact += self.debris * (3200 * noise**9 + 1150 * sin(2680 * t) * sin(65 * t))
            self.debris *= tail_decay
            if rain:
                contact += noise * (150 + 540 * wind)
            contact += self.scrape_level * (2600 * noise + 1450 * sin(4215 * t + sin(224 * t)))
            hit = self.crash * (7100 * sin(355 * t + 10 * self.crash) + 6200 * noise * self.crash)
            hit += 3200 * self.shift * (sin(485 * t) + 0.32 * noise)
            self.crash *= decay
            self.shift *= decay * decay
            motor = motors[i]
            if rival_bank is not None:
                other = rival_bank[i]
                if self.stereo and not self.capture:
                    for scale in (1 - self.pan, 1 + self.pan):
                        engine.append(
                            int(
                                max(-16000, min(16000, motor + scale * other))
                                * self.volume
                                * self.engine
                            )
                        )
                else:
                    motor += other
            if rival_bank is None or not self.stereo or self.capture:
                engine.append(int(max(-16000, min(16000, motor)) * self.volume * self.engine))
            fx.append(
                int(
                    16300 * math.tanh((hit + contact + squeal) / 16300) * self.volume * self.effects
                )
            )
        if self.capture:
            self.capture(array("h", (a + b for a, b in zip(engine, fx, strict=True))).tobytes())
        for channel, bank in zip(self.channels[:2], (engine, fx), strict=True):
            if self.capture:
                continue
            if not channel.get_queue():
                chunk = pygame.mixer.Sound(buffer=bank if len(bank) == 2 * n else self.pcm(bank))
                if not channel.get_busy():
                    channel.play(chunk)
                else:
                    channel.queue(chunk)

    def update_engine(self, speed, active):
        if not active:
            self.update_game([], False)
