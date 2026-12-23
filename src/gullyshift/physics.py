"""Deterministic force-based vehicle simulation. Positions use world units."""

import math
from dataclasses import dataclass, field

from pygame import Vector2

from gullyshift.garage import Appearance, Handling
from gullyshift.track import Track
from gullyshift.vehicle import (
    GRAVITY,
    METRES_PER_UNIT,
    Damage,
    Vehicle,
    clamp,
    torque_curve,
    tyre_force,
)

STEP = 1 / 120
RADIUS = 12  # world units


@dataclass(frozen=True)
class Input:
    throttle: float = 0
    steer: float = 0
    brake: bool = False
    handbrake: bool = False
    nitro: bool = False
    rear: bool = False
    grass: bool = False
    brake_strength: float = 1


@dataclass
class Car:
    position: Vector2
    heading: float
    velocity: Vector2 = field(default_factory=Vector2)
    sliding: bool = False
    reverse_hold: float = 0
    nitro: float = 100
    boosting: bool = False
    braking: bool = False
    wheel_phase: float = 0
    wheel_angles: tuple = (0.0, 0.0, 0.0, 0.0)
    previous_pose: tuple | None = None
    body_roll: float = 0
    body_pitch: float = 0
    heave: float = 0

    nitro_locked: bool = False
    impact: float = 0
    impact_event: float = 0
    scrape_event: float = 0
    tune: Handling = field(default_factory=Handling)
    appearance: Appearance = field(default_factory=Appearance)
    vehicle: Vehicle = field(default_factory=Vehicle)
    damage: Damage = field(default_factory=Damage)
    yaw_rate: float = 0
    steer_angle: float = 0
    rear_lock: float = 0
    longitudinal_accel: float = 0
    lateral_accel: float = 0
    slip_angle: float = 0
    front_grip: float = 1
    rear_grip: float = 1
    throttle_load: float = 0
    rpm: float = 850
    gear: int = 1
    shift_time: float = 0
    assist: bool = False
    surface: str = "asphalt"
    road_tangent: Vector2 = field(default_factory=lambda: Vector2(1, 0))

    def interpolated(self, fraction):
        """Render-only state. Never feed an interpolated pose back into the tyres."""
        if self.previous_pose is None or fraction >= 1 or self.damage.totaled:
            return self
        from copy import copy

        old, heading, wheels = self.previous_pose
        if self.position.distance_squared_to(old) > 100:
            return self
        result = copy(self)
        result.position = old.lerp(self.position, fraction)
        result.heading = heading + math.remainder(self.heading - heading, math.tau) * fraction
        result.wheel_angles = tuple(
            a + math.remainder(b - a, math.tau) * fraction
            for a, b in zip(wheels, self.wheel_angles, strict=True)
        )
        return result

    @classmethod
    def at_start(cls, track: Track, tune=None, appearance=None, vehicle=None):
        direction = (track.path[1] - track.path[0]).normalize()
        return cls(
            track.path[0].copy(),
            math.atan2(direction.y, direction.x),
            tune=tune or Handling(),
            appearance=appearance or Appearance(),
            vehicle=vehicle or Vehicle(),
        )

    def contact(self, normal, delta_v, tangent_speed=0, dt=0):
        self.damage.contact(normal, self.heading, delta_v, tangent_speed, dt)
        self.impact = max(self.impact, delta_v / METRES_PER_UNIT)
        self.impact_event = max(self.impact_event, delta_v)
        self.scrape_event = max(self.scrape_event, abs(tangent_speed))
        if self.damage.totaled:
            self.velocity *= 0
            self.boosting = self.sliding = False

    def step(self, controls: Input, track: Track, dt=STEP, wet=False):
        if self.damage.totaled or dt <= 0:
            return
        self.previous_pose = (self.position.copy(), self.heading, self.wheel_angles)
        self.impact = 0
        self.braking = controls.brake or controls.handbrake
        self.wheel_phase = (
            self.wheel_phase
            + self.velocity.dot(Vector2(math.cos(self.heading), math.sin(self.heading)))
            * METRES_PER_UNIT
            / self.vehicle.wheel_radius
            * dt
        ) % math.tau
        v = self.vehicle
        forward = Vector2(math.cos(self.heading), math.sin(self.heading))
        side = Vector2(-forward.y, forward.x)
        vx = self.velocity.dot(forward) * METRES_PER_UNIT
        vy = self.velocity.dot(side) * METRES_PER_UNIT
        speed = math.hypot(vx, vy)
        # Steering rack travel tapers at highway speeds. Retain countersteer
        # authority after a rear slide starts.
        limit = 1 - 0.38 * clamp((speed - 18) / 24, 0, 1) * (
            1 - clamp(abs(self.slip_angle) * 4, 0, 1)
        )
        target_steer = clamp(controls.steer, -limit, limit) * v.max_steer
        target_steer *= 1 - 0.55 * self.damage.steering / 100
        rate = 1.9 * (self.tune.handling / 1.35) / (1 + speed / 55)
        self.steer_angle += clamp(target_steer - self.steer_angle, -rate * dt, rate * dt)
        recovery = 0.43 + 0.19 * min(1, abs(self.slip_angle) * 3) + 0.10 * min(1, speed / 22)
        if wet or self.surface != "asphalt":
            recovery += 0.13
        self.rear_lock += (float(controls.handbrake) - self.rear_lock) * (
            1 - math.exp(-dt / (0.20 if controls.handbrake else recovery))
        )
        throttle = clamp(controls.throttle, 0, 1)
        self.throttle_load += (throttle - self.throttle_load) * (1 - math.exp(-dt / 0.12))
        if controls.brake and abs(vx) < 0.7 and not throttle:
            self.reverse_hold += dt
        elif not (controls.brake and vx < 0 and self.reverse_hold >= 0.3):
            self.reverse_hold = 0
        self.boosting = bool(
            controls.nitro
            and throttle
            and vx > 3
            and self.nitro > 0
            and not self.nitro_locked
            and not controls.brake
        )
        self._transmission(vx, throttle, controls.brake, dt)
        ratio = v.gears[self.gear - 1] * v.final_drive
        engine = v.torque * torque_curve(self.rpm) * ratio * 0.87 / v.wheel_radius
        engine *= self.tune.acceleration / 245 * (1 - 0.75 * self.damage.engine / 100)
        engine *= clamp((self.tune.top_speed * METRES_PER_UNIT - vx) / 2, 0, 1)
        engine *= 0 if self.shift_time > 0 else 1
        if self.boosting:
            engine *= 1.35
        drive = min(throttle, 0.76 * throttle + 0.24 * self.throttle_load) * engine
        if controls.brake:
            if vx > 0.15:
                drive = (
                    -self.tune.braking / 360 * v.mass * 8.4 * clamp(controls.brake_strength, 0, 1)
                )
            elif self.reverse_hold >= 0.3:
                drive = -v.mass * 3.5 if vx > -3.5 else 0
            else:
                drive = 0
        elif vx < 0:
            drive = throttle * v.mass * 5
        elif not throttle:
            drive = -math.copysign(v.mass * min(2.4, speed * 0.035), vx) if abs(vx) > 0.05 else 0
        if self.surface == "gravel" and abs(vx) > 0.15:
            drive -= math.copysign(min(0.8, 0.065 * speed) * v.mass, vx)
        resistance = 0.5 * 1.225 * v.drag_area * speed * speed + v.mass * 0.12
        if abs(vx) > 0.05:
            drive -= math.copysign(min(resistance, abs(vx) * v.mass / dt), vx)
        # Limit acceleration by the tyres, including longitudinal weight transfer.
        transfer = clamp(
            v.mass * self.longitudinal_accel * v.height / v.wheelbase,
            -v.mass * GRAVITY * 0.22,
            v.mass * GRAVITY * 0.22,
        )
        front_load = v.mass * GRAVITY * v.front_fraction - transfer
        rear_load = v.mass * GRAVITY - front_load
        grass = controls.grass or self.surface == "grass"
        mu = (
            v.friction
            * (self.tune.grip / 8.5)
            * (0.72 if wet else 1)
            * (0.55 if grass else 0.74 if self.surface == "gravel" else 1)
        )
        mu *= 1 - 0.40 * self.damage.tyres / 100
        # Road-car balance favours front saturation before rear saturation.
        front_cap, rear_cap = mu * front_load * 0.90, mu * rear_load * 1.08
        rear_cap *= 1 - 0.60 * self.rear_lock
        if controls.brake and vx > 0.15:
            fx_f, fx_r = drive * 0.62, drive * 0.38
        elif v.drive == "FWD" and not controls.brake:
            fx_f, fx_r = drive, 0
        else:
            fx_f, fx_r = 0, drive
        # The handbrake acts on the rear axle.
        if self.rear_lock > 0 and speed > 0.2:
            fx_r -= math.copysign(rear_cap * 0.8 * self.rear_lock, vx or 1)
        # Reserve lateral authority under power through a bounded traction limit.
        drive_limit = 0.92 if controls.brake else 0.98 - 0.30 * abs(self.steer_angle) / v.max_steer
        fx_f = clamp(fx_f, -front_cap * drive_limit, front_cap * drive_limit)
        fx_r = clamp(fx_r, -rear_cap * drive_limit, rear_cap * drive_limit)
        cap_f = math.sqrt(max(0, front_cap**2 - fx_f**2))
        cap_r = math.sqrt(max(0, rear_cap**2 - fx_r**2))
        lf, lr = v.wheelbase * (1 - v.front_fraction), v.wheelbase * v.front_fraction
        # Reverse changes the steering sign. Blend to a damped kinematic model at low speed.
        direction = 1 if vx >= 0 else -1
        denominator = max(abs(vx), 4)
        alpha_f = math.atan2(vy + lf * self.yaw_rate, denominator) - direction * self.steer_angle
        alpha_r = math.atan2(vy - lr * self.yaw_rate, denominator)
        fy_f = tyre_force(alpha_f, v.front_stiffness, cap_f)
        fy_r = tyre_force(alpha_r, v.rear_stiffness, cap_r)
        fy_f *= math.cos(self.steer_angle)
        self.front_grip = cap_f / front_cap if front_cap else 0
        self.rear_grip = cap_r / (mu * rear_load) if mu * rear_load else 0
        blend = clamp((abs(vx) - 1) / 4, 0, 1)
        blend = blend * blend * (3 - 2 * blend)
        yaw_target = vx * math.tan(self.steer_angle) / v.wheelbase
        lateral_target = yaw_target * lr
        low_ay = clamp(
            self.yaw_rate * vx + (lateral_target - vy) / 0.12, -mu * GRAVITY, mu * GRAVITY
        )
        ay = blend * (fy_f + fy_r) / v.mass + (1 - blend) * low_ay
        yaw_accel = blend * (lf * fy_f - lr * fy_r) / v.inertia
        yaw_accel += (1 - blend) * (yaw_target - self.yaw_rate) / 0.12
        # Passive aligning moment limits runaway rotation after tyre saturation.
        yaw_limit = mu * GRAVITY / max(speed, 1)
        excess_yaw = max(0, abs(self.yaw_rate) - yaw_limit)
        yaw_accel -= blend * (0.65 * self.yaw_rate + math.copysign(5 * excess_yaw, self.yaw_rate))
        if self.assist:
            # Stability control applies a bounded corrective yaw moment.
            desired = clamp(yaw_target, -yaw_limit * 0.8, yaw_limit * 0.8)
            yaw_accel += clamp((desired - self.yaw_rate) * 4, -6, 6) * (1 - 0.75 * self.rear_lock)
        ax = (fx_f * math.cos(self.steer_angle) + fx_r - fy_f * math.sin(self.steer_angle)) / v.mass
        self.longitudinal_accel = ax
        self.lateral_accel = ay
        # Filter the sprung mass separately from instantaneous tyre loads.
        settle = 1 - math.exp(-dt * 11)
        self.body_roll += (clamp(-ay * v.height * 0.012, -0.095, 0.095) - self.body_roll) * settle
        self.body_pitch += (clamp(-ax * 0.005, -0.048, 0.048) - self.body_pitch) * settle
        bump = 0.19 * math.sin(self.wheel_phase * 3) if self.surface != "asphalt" else 0.0
        self.heave += (bump - self.heave) * settle
        # Wheel centre velocity from rigid-body rotation, projected onto each
        # rolling direction. Inside and outside tyres take different paths.
        turns = []
        for i, phase in enumerate(self.wheel_angles):
            rear = i < 2
            angle = 0 if rear else self.steer_angle
            across = (1 if i % 2 else -1) * 0.30 * v.wheelbase
            along = -lr if rear else lf
            travel = (vx - self.yaw_rate * across) * math.cos(angle) + (
                vy + self.yaw_rate * along
            ) * math.sin(angle)
            if rear:
                travel *= 1 - self.rear_lock
            turns.append((phase + travel * dt / v.wheel_radius) % math.tau)
        self.wheel_angles = tuple(turns)
        # Account for rotation of the body frame when integrating world velocity.
        new_vx = vx + (ax + self.yaw_rate * vy) * dt
        new_vy = vy + (ay - self.yaw_rate * vx) * dt
        if not throttle and not controls.brake and abs(vx) < 0.15:
            new_vx = 0
        self.yaw_rate = clamp(self.yaw_rate + yaw_accel * dt, -4, 4)
        self.heading = (self.heading + self.yaw_rate * dt + math.pi) % math.tau - math.pi
        new_forward = Vector2(math.cos(self.heading), math.sin(self.heading))
        new_side = Vector2(-new_forward.y, new_forward.x)
        self.velocity = (new_forward * new_vx + new_side * new_vy) / METRES_PER_UNIT
        self._move(track, dt)
        forward = Vector2(math.cos(self.heading), math.sin(self.heading))
        side = Vector2(-forward.y, forward.x)
        vx, vy = self.velocity.dot(forward), self.velocity.dot(side)
        self.slip_angle = math.atan2(vy, max(abs(vx), 1)) if vx >= 0 else 0
        self.sliding = self.velocity.length() * METRES_PER_UNIT > 4 and abs(self.slip_angle) > 0.10
        if self.boosting:
            self.nitro = max(0, self.nitro - 32 * dt)
            if self.nitro == 0:
                self.nitro_locked = True
        else:
            self.nitro = min(100, self.nitro + (16 if self.sliding else 4) * dt)
            if self.nitro >= 20:
                self.nitro_locked = False

    def _transmission(self, vx, throttle, brake, dt):
        v = self.vehicle
        self.shift_time = max(0, self.shift_time - dt)
        ratio = v.gears[self.gear - 1] * v.final_drive
        rpm = abs(vx) / v.wheel_radius * ratio * 60 / math.tau
        if not brake and self.shift_time == 0:
            if rpm > 6000 and self.gear < len(v.gears):
                self.gear += 1
                self.shift_time = 0.12
            elif rpm < 1800 and self.gear > 1:
                self.gear -= 1
                self.shift_time = 0.12
        if self.shift_time > 0.115:
            rpm = abs(vx) / v.wheel_radius * v.gears[self.gear - 1] * v.final_drive * 60 / math.tau
        target = clamp(rpm, 850 + throttle * 400, 6800)
        self.rpm += (target - self.rpm) * (1 - math.exp(-dt / 0.09))

    def _wall(self, normal, dt):
        normal_speed = self.velocity.dot(normal)
        if normal_speed >= 0:
            return
        tangent = self.velocity - normal * normal_speed
        delta_v = -normal_speed * METRES_PER_UNIT * 1.08
        self.contact(normal, delta_v, tangent.length() * METRES_PER_UNIT, dt)
        self.velocity = tangent * 0.96 - normal * normal_speed * 0.08
        self.yaw_rate *= 0.7

    def _move(self, track, dt):
        # Sweep in steps shorter than the car radius, including at boosted speeds.
        steps = max(1, min(64, math.ceil(self.velocity.length() * dt / (RADIUS / 2))))
        sub = dt / steps
        for _ in range(steps):
            self.position += self.velocity * sub
            center, tangent, distance = track.nearest(self.position)
            self.road_tangent = tangent
            limit = track.width / 2 - RADIUS
            self.surface = (
                "grass"
                if distance > limit - 8
                else "gravel"
                if distance > limit - 11
                else "asphalt"
            )
            if distance > limit:
                normal = (center - self.position).normalize()
                self.position = center - normal * limit
                self._wall(normal, sub)
            for item in track.scenery or ():
                dims = {"barrier": (32, 5), "wall": (38, 7), "market": (32, 25), "lamp": (3, 3)}
                if item["kind"] not in dims:
                    continue
                width, depth = dims[item["kind"]]
                center = Vector2(item["x"], item["y"])
                axis = Vector2(1, 0).rotate(90 * item["rotation"])
                side = Vector2(-axis.y, axis.x)
                rel = self.position - center
                x, y = rel.dot(axis), rel.dot(side)
                closest = center + axis * clamp(x, -width, width) + side * clamp(y, -depth, depth)
                delta = self.position - closest
                if delta.length_squared() >= RADIUS**2:
                    continue
                if delta.length_squared() < 1e-8:
                    normal = (
                        axis * (1 if x >= 0 else -1)
                        if width - abs(x) < depth - abs(y)
                        else side * (1 if y >= 0 else -1)
                    )
                    closest = (
                        center + axis * math.copysign(width, x) + side * y
                        if abs(normal.dot(axis)) > 0.5
                        else center + side * math.copysign(depth, y) + axis * x
                    )
                else:
                    normal = delta.normalize()
                self.position = closest + normal * RADIUS
                self._wall(normal, sub)
            if self.damage.totaled:
                self.velocity *= 0
                break

    @property
    def speed_kmh(self):
        return round(self.velocity.length() * METRES_PER_UNIT * 3.6)

    @property
    def reversing(self):
        return self.velocity.dot(Vector2(math.cos(self.heading), math.sin(self.heading))) < -2
