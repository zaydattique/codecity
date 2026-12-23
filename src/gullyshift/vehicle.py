"""Vehicle parameters, damage and force helpers in SI units."""

import math
from dataclasses import dataclass

# One world coordinate unit is 10 cm. Track geometry stays in world units.
METRES_PER_UNIT = 0.1
GRAVITY = 9.81


@dataclass(frozen=True)
class Vehicle:
    cylinders: int = 4
    engine_layout: str = "inline"
    mass: float = 1350
    wheelbase: float = 2.55
    front_fraction: float = 0.53
    inertia: float = 2150
    drive: str = "RWD"
    front_stiffness: float = 76000
    rear_stiffness: float = 81000
    friction: float = 1.02
    torque: float = 260
    final_drive: float = 3.9
    wheel_radius: float = 0.31
    drag_area: float = 0.72
    max_steer: float = 0.52
    height: float = 0.52
    gears: tuple[float, ...] = (3.6, 2.15, 1.45, 1.05, 0.82)


# Game-tuned profiles for the existing garage IDs.
VEHICLES = {
    "alto": Vehicle(
        cylinders=3,
        mass=850,
        wheel_radius=0.28,
        final_drive=4.38,
        wheelbase=2.46,
        front_fraction=0.62,
        inertia=1120,
        drive="FWD",
        front_stiffness=48000,
        rear_stiffness=44000,
        torque=56,
        drag_area=0.56,
        height=0.53,
    ),
    "wagon": Vehicle(
        mass=1050,
        wheelbase=2.40,
        wheel_radius=0.28,
        cylinders=3,
        final_drive=4.2,
        front_fraction=0.61,
        inertia=1600,
        drive="FWD",
        front_stiffness=58000,
        rear_stiffness=51000,
        torque=85,
        drag_area=0.70,
        height=0.69,
        friction=0.95,
    ),
    "mark_ii": Vehicle(
        cylinders=6,
        mass=1510,
        wheelbase=2.73,
        wheel_radius=0.315,
        front_fraction=0.54,
        inertia=2550,
        torque=290,
        front_stiffness=80000,
        rear_stiffness=85000,
        drag_area=0.73,
    ),
    "raat": Vehicle(
        mass=1040, wheelbase=2.4, wheel_radius=0.29, torque=164, inertia=1670, final_drive=4.1
    ),
    "badal": Vehicle(
        mass=1050,
        wheelbase=2.425,
        wheel_radius=0.285,
        cylinders=3,
        final_drive=4.14,
        front_fraction=0.61,
        inertia=1470,
        drive="FWD",
        front_stiffness=68000,
        rear_stiffness=62000,
        torque=104,
        drag_area=0.68,
        height=0.55,
    ),
    "safar": Vehicle(
        cylinders=6,
        engine_layout="v",
        mass=1580,
        wheelbase=2.85,
        wheel_radius=0.315,
        gears=(3.52, 2.04, 1.4, 1.0, 0.716, 0.586),
        front_fraction=0.52,
        inertia=2780,
        torque=320,
        front_stiffness=85000,
        rear_stiffness=90000,
        drag_area=0.76,
        max_steer=0.49,
    ),
}


@dataclass
class Damage:
    front: float = 0
    rear: float = 0
    left: float = 0
    right: float = 0
    tyres: float = 0
    steering: float = 0
    engine: float = 0
    scratches: float = 0
    totaled: bool = False

    def contact(self, outward, heading, delta_v, tangent_speed=0, dt=0):
        if self.totaled:
            return
        from pygame import Vector2

        forward = Vector2(math.cos(heading), math.sin(heading))
        side = Vector2(-forward.y, forward.x)
        toward = -outward
        longitudinal, lateral = toward.dot(forward), toward.dot(side)
        region = (
            ("front" if longitudinal > 0 else "rear")
            if abs(longitudinal) >= abs(lateral)
            else ("left" if lateral < 0 else "right")
        )
        wear = min(0.35, abs(tangent_speed) * dt * 0.4)
        self.scratches = min(100, self.scratches + wear)
        if wear and region in ("left", "right"):
            setattr(self, region, max(getattr(self, region), min(12, getattr(self, region) + wear)))
        severity = max(0, delta_v - 1.5)
        if not severity:
            return
        amount = severity * severity * 0.42
        setattr(self, region, min(100, getattr(self, region) + amount))
        self.tyres = min(100, self.tyres + amount * 0.22)
        self.steering = min(100, self.steering + amount * (0.65 if region == "front" else 0.43))
        self.engine = min(100, self.engine + amount * (0.8 if region == "front" else 0.12))
        self.totaled = delta_v >= 16 or max(self.front, self.rear, self.left, self.right) >= 95

    @property
    def condition(self):
        return max(0, 100 - max(self.front, self.rear, self.left, self.right))


def clamp(value, low, high):
    return max(low, min(high, value))


def tyre_force(slip, stiffness, capacity):
    if capacity <= 0:
        return 0.0
    return -capacity * math.tanh(stiffness * slip / capacity)


def torque_curve(rpm):
    # Broad, smooth approximation of a naturally aspirated road engine.
    return clamp(1 - ((rpm - 4100) / 5300) ** 2, 0.35, 1)


def damage_marks(damage):
    """Small body-panel marks in the shared vehicle model coordinates."""
    if damage is None:
        return
    if damage.front >= 3:
        yield (65, 57, 49), [(12, -5, 10.5), (20, -4, 10.5), (18, 2, 10.5), (14, 1, 10.5)]
    if damage.rear >= 3:
        yield (65, 57, 49), [(-22.3, -7, 4), (-22.3, 2, 4), (-22.3, 4, 6), (-22.3, -6, 7)]
    for amount, side in ((damage.left, -10.3), (damage.right, 10.3)):
        if amount >= 2 or damage.scratches >= 5:
            yield (146, 135, 113), [(-13, side, 6), (8, side, 7), (5, side, 7.6), (-12, side, 6.7)]
