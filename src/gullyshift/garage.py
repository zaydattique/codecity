"""Vehicle catalog, tuning and validated local garage profiles."""

import json
import math
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from gullyshift.body_styles import STYLES
from gullyshift.career import validate_career
from gullyshift.resources import resource_root

PAINTS = ((241, 105, 40), (65, 132, 166), (194, 185, 158), (114, 148, 108))
PAINT_NAMES = ("Racing orange", "Canal blue", "Sand", "Olive")
WHEELS = ("Five spoke", "Disc", "Mesh")
DECALS = ("Clean", "Twin stripe", "Side slash")
UPGRADES = ("Engine", "Tyres", "Brakes", "Suspension")
MAX_LEVEL = 3
UPGRADE_COSTS = (150, 300, 500)


@dataclass(frozen=True)
class Handling:
    acceleration: float = 245
    top_speed: float = 460
    handling: float = 1.35
    braking: float = 360
    grip: float = 8.5


@dataclass(frozen=True)
class Appearance:
    paint: int = 0
    wheels: int = 0
    decal: int = 0
    body: int = 0

    @property
    def color(self):
        return PAINTS[self.paint]


@dataclass(frozen=True)
class CarSpec:
    id: str
    name: str
    class_name: str
    body: int
    base: Handling
    cost: int
    finishes: int


def load_catalog() -> tuple[CarSpec, ...]:
    raw = json.loads((resource_root() / "data" / "cars.json").read_text(encoding="utf-8"))
    cars = []
    for item in raw:
        values = dict(item)
        base = Handling(**{k: values.pop(k) for k in asdict(Handling())})
        values["class_name"] = values.pop("class")
        cars.append(CarSpec(base=base, **values))
    if not cars or len({c.id for c in cars}) != len(cars) or cars[0].cost != 0:
        raise ValueError("Invalid car catalog")
    for car in cars:
        if (
            not 0 <= car.body < len(STYLES)
            or car.cost < 0
            or car.finishes < 0
            or any(not math.isfinite(v) or v <= 0 for v in asdict(car.base).values())
        ):
            raise ValueError("Invalid car specification")
    return tuple(cars)


@dataclass
class Build:
    paint: int = 0
    wheels: int = 0
    decal: int = 0
    levels: list[int] = field(default_factory=lambda: [0, 0, 0, 0])

    def appearance(self, spec: CarSpec) -> Appearance:
        return Appearance(self.paint, self.wheels, self.decal, spec.body)

    def tune(self, spec: CarSpec) -> Handling:
        engine, handling, brakes, suspension = self.levels
        base = spec.base
        return replace(
            base,
            acceleration=base.acceleration * (1 + 0.06 * engine),
            top_speed=base.top_speed * (1 + 0.04 * engine),
            handling=base.handling * (1 + 0.04 * handling + 0.025 * suspension),
            grip=base.grip * (1 + 0.08 * handling + 0.035 * suspension),
            braking=base.braking * (1 + 0.09 * brakes),
        )


@dataclass
class Profile:
    credits: int = 0
    finishes: int = 0
    active: str = "alto"
    builds: dict[str, Build] = field(
        default_factory=lambda: {"alto": Build(), "wagon": Build(), "badal": Build()}
    )

    medals: dict[str, int] = field(default_factory=dict)
    awards: dict[str, dict] = field(default_factory=dict)

    def validate(self, catalog: tuple[CarSpec, ...]):
        validate_career(self.medals, self.awards)
        ids = {car.id for car in catalog}
        if (
            type(self.credits) is not int
            or self.credits < 0
            or type(self.finishes) is not int
            or self.finishes < 0
            or not isinstance(self.builds, dict)
            or not self.builds.keys() <= ids
            or catalog[0].id not in self.builds
            or not isinstance(self.active, str)
            or self.active not in self.builds
        ):
            raise ValueError("Invalid garage profile")
        for build in self.builds.values():
            if not isinstance(build, Build):
                raise ValueError("Invalid car build")
            for value, limit in (
                (build.paint, len(PAINTS)),
                (build.wheels, len(WHEELS)),
                (build.decal, len(DECALS)),
            ):
                if type(value) is not int or not 0 <= value < limit:
                    raise ValueError("Invalid appearance")
            if (
                not isinstance(build.levels, list)
                or len(build.levels) != len(UPGRADES)
                or any(type(n) is not int or not 0 <= n <= MAX_LEVEL for n in build.levels)
            ):
                raise ValueError("Invalid upgrade levels")

    def buy_car(self, spec: CarSpec):
        if spec.id in self.builds:
            raise ValueError("Already owned")
        if self.finishes < spec.finishes:
            raise ValueError(f"Finish {spec.finishes} circuits to unlock")
        if self.credits < spec.cost:
            raise ValueError("Insufficient credits")
        self.credits -= spec.cost
        self.builds[spec.id] = Build()
        self.active = spec.id

    def upgrade(self, car_id: str, category: int):
        build = self.builds[car_id]
        level = build.levels[category]
        if level >= MAX_LEVEL:
            raise ValueError("Maximum level")
        cost = UPGRADE_COSTS[level]
        if self.credits < cost:
            raise ValueError("Insufficient credits")
        self.credits -= cost
        build.levels[category] += 1


def load_profile(path: Path, catalog: tuple[CarSpec, ...]) -> Profile:
    if not path.exists():
        profile = Profile()
        profile.validate(catalog)
        return profile
    try:
        if path.stat().st_size > 16 * 1024 * 1024:
            raise ValueError("Garage file is too large")
        obj = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(obj, dict) or set(obj) not in (
            {"credits", "finishes", "active", "builds"},
            {"credits", "finishes", "active", "builds", "medals", "awards"},
        ):
            raise ValueError("Invalid garage fields")
        builds = obj.pop("builds")
        if not isinstance(builds, dict):
            raise ValueError("Invalid garage builds")
        if any(
            not isinstance(value, dict) or set(value) != {"paint", "wheels", "decal", "levels"}
            for value in builds.values()
        ):
            raise ValueError("Invalid car build fields")
        # Preserve old IDs, balances and equipped builds. Add the free starters.
        for value in builds.values():
            if isinstance(value["levels"], list) and len(value["levels"]) == 3:
                value["levels"].append(0)
        for spec in catalog:
            if spec.cost == 0:
                builds.setdefault(spec.id, asdict(Build()))
        profile = Profile(**obj, builds={key: Build(**value) for key, value in builds.items()})
        profile.validate(catalog)
        return profile
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise ValueError(f"Could not read garage: {exc}") from exc


def save_profile(path: Path, profile: Profile, catalog: tuple[CarSpec, ...]):
    profile.validate(catalog)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(asdict(profile), indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def paint_shade(color: tuple[int, int, int], light: float) -> tuple[int, int, int]:
    return tuple(min(255, max(0, round(channel * light))) for channel in color)
