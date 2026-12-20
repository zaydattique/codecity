"""Validated personal bests stored beside local settings."""

import json
import math
from pathlib import Path


def load_records(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        if path.stat().st_size > 4096:
            raise ValueError("Records file is too large")
        obj = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(obj, dict) or set(obj) - {"best_race", "best_lap", "best_drift"}:
            raise ValueError("Invalid record fields")
        for key, value in obj.items():
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value <= 0
                or (key == "best_drift" and type(value) is not int)
            ):
                raise ValueError("Invalid record value")
        return obj
    except (OSError, TypeError, ValueError) as exc:
        raise ValueError(f"Could not read records: {exc}") from exc


def save_result(path: Path, race) -> dict:
    records = load_records(path)
    values = {
        "best_race": race.elapsed,
        "best_lap": min(race.lap_times),
        "best_drift": race.drift.total,
    }
    for key, value in values.items():
        if value > 0:
            choose = max if key == "best_drift" else min
            records[key] = choose(records.get(key, value), value)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
    return records
