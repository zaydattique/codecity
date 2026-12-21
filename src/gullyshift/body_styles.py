"""Original body proportions inspired by the reference vehicles.

Coordinates are stylised game units, not manufacturer CAD measurements.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class BodyStyle:
    scale: tuple[float, float, float]
    cabin: tuple[float, float, float, float, float]
    lamp: str
    grille: str


STYLES = (
    BodyStyle((0.87, 0.92, 0.98), (-19, -15, 1, 7, 19), "vertical", "small"),
    BodyStyle((0.92, 0.92, 1.28), (-20, -18, 3, 8, 23), "tall", "wide"),
    BodyStyle((0.95, 1.00, 1.03), (-18, -12, 1, 8, 19), "swept", "wide"),
    BodyStyle((1.07, 0.97, 0.95), (-12, -8, 1, 7, 17), "square", "slats"),
    BodyStyle((1.15, 1.04, 0.97), (-14, -8, 2, 9, 18), "rect", "slats"),
    BodyStyle((1.19, 1.07, 0.92), (-13, -7, 3, 10, 17), "triple", "split"),
)
