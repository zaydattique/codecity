import math

from pygame import Vector2

from gullyshift.effects import Effects
from gullyshift.physics import Car


def test_impact_survives_physics_frame_and_produces_bounded_effects():
    car = Car(Vector2(), 0)
    car.contact(Vector2(-1, 0), 8)
    assert car.impact_event == 8
    effects = Effects(1)
    effects.step(car, 1 / 120)
    assert effects.shake > 0
    assert 0 < len(effects.debris) <= 60
    car.impact_event = 0
    for _ in range(120):
        effects.step(car, 1 / 120)
    assert not effects.debris
    assert effects.shake == 0


def test_damage_remains_after_minor_contact():
    car = Car(Vector2(), 0)
    car.contact(Vector2(-1, 0), 9)
    condition = car.damage.condition
    car.contact(Vector2(0, 1), 0.5)
    assert car.damage.condition == condition < 100
    assert math.isfinite(car.impact_event)
