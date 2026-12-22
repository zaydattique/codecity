"""Local career medals and idempotent, profile-backed race rewards."""

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache

from gullyshift.resources import resource_root
from gullyshift.track import TRACK_IDS

CAREER_MODES = ("circuit", "drift", "time_trial")
PARTS = ("base", "position", "clean", "tier", "first")
DRIFT_TIERS = (100, 500, 1200)
EVENT_KEYS = {f"{track}/{mode}" for track in TRACK_IDS for mode in CAREER_MODES}


@lru_cache(maxsize=1)
def gold_times():
    data = json.loads((resource_root() / "data" / "career.json").read_text(encoding="utf-8"))
    times = data["gold_seconds"]
    if set(times) != set(TRACK_IDS) or any(
        type(t) not in (int, float) or not math.isfinite(t) or t <= 0 for t in times.values()
    ):
        raise ValueError("Invalid career times")
    return times


def validate_career(medals, awards):
    if not isinstance(medals, dict) or not isinstance(awards, dict):
        raise ValueError("Invalid career data")
    if any(k not in EVENT_KEYS or type(v) is not int or not 1 <= v <= 3 for k, v in medals.items()):
        raise ValueError("Invalid career medals")
    for key, receipt in awards.items():
        if not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{32}", key):
            raise ValueError("Invalid award ID")
        if not isinstance(receipt, dict) or set(receipt) != {"event", "medal", "parts"}:
            raise ValueError("Invalid award receipt")
        parts = receipt["parts"]
        if (
            receipt["event"] not in EVENT_KEYS
            or type(receipt["medal"]) is not int
            or not 1 <= receipt["medal"] <= 3
            or not isinstance(parts, dict)
            or set(parts) != set(PARTS)
            or any(type(n) is not int or not 0 <= n <= 400 for n in parts.values())
        ):
            raise ValueError("Invalid award values")


@dataclass(frozen=True)
class Receipt:
    event: str
    medal: int
    parts: dict

    @property
    def total(self):
        return sum(self.parts.values())


def award(profile, run_id, track_id, mode, race, rank, gold_seconds):
    """Apply once to a candidate profile. Caller persists the entire profile atomically."""
    event = f"{track_id}/{mode}"
    if event not in EVENT_KEYS or not re.fullmatch(r"[0-9a-f]{32}", run_id):
        return None
    if run_id in profile.awards:
        stored = profile.awards[run_id]
        return Receipt(**stored) if stored["event"] == event else None
    if not race.finished or race.dnf or not math.isfinite(race.elapsed) or race.elapsed <= 0:
        return None
    parts = dict.fromkeys(PARTS, 0)
    if mode == "circuit":
        if (
            race.target_laps != 3
            or race.completed < 3
            or type(rank) is not int
            or not 1 <= rank <= 4
        ):
            return None
        medal = 4 - min(rank, 3)
        parts.update(base=200, position=(100, 70, 40, 0)[rank - 1], clean=50 if race.clean else 0)
    elif mode == "drift":
        score = race.drift.total
        if race.time_limit != 90 or race.elapsed < 90 or score < DRIFT_TIERS[0]:
            return None
        medal = sum(score >= threshold for threshold in DRIFT_TIERS)
        parts.update(base=100, tier=100 * medal)
    else:
        if race.target_laps != 1 or race.completed < 1 or gold_seconds <= 0:
            return None
        medal = (
            3 if race.elapsed <= gold_seconds else 2 if race.elapsed <= gold_seconds * 1.25 else 1
        )
        parts.update(base=100, tier=(medal - 1) * 100)
    if event not in profile.medals:
        parts["first"] = 150
    profile.medals[event] = max(profile.medals.get(event, 0), medal)
    profile.awards[run_id] = {"event": event, "medal": medal, "parts": parts}
    profile.credits += sum(parts.values())
    if mode == "circuit":
        profile.finishes += 1
    return Receipt(event, medal, parts)


MEDALS = ("No medal", "Bronze", "Silver", "Gold")


def reward_hint(mode):
    return {
        "circuit": "200 CR finish  /  Up to 100 CR position  /  50 CR clean",
        "drift": "100 CR finish  /  100 to 300 CR by score",
        "time_trial": "100 CR finish  /  100 to 300 CR by medal",
    }.get(mode, "Local race  /  No career rewards")
