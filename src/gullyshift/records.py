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


def load_events(path: Path, legacy_path: Path | None = None) -> dict:
    from gullyshift.session import MODE_IDS
    from gullyshift.studio_data import valid_id
    from gullyshift.track import TRACK_IDS

    if not path.exists():
        legacy = load_records(legacy_path) if legacy_path else {}
        if not legacy:
            return {}
        return {
            "canal_ring/circuit": {
                {"best_race": "best_time"}.get(k, k): v for k, v in legacy.items()
            }
        }
    try:
        if path.stat().st_size > 262144:
            raise ValueError("Events file is too large")
        obj = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("Invalid events")
        for key in obj:
            parts = key.split("/")
            if (
                len(parts) != 2
                or parts[1] not in MODE_IDS
                or (parts[0] not in TRACK_IDS and not valid_id(parts[0]))
            ):
                raise ValueError("Invalid event key")
        for entry in obj.values():
            if not isinstance(entry, dict) or set(entry) - {
                "best_time",
                "best_lap",
                "best_drift",
                "best_rank",
            }:
                raise ValueError("Invalid event fields")
            for key, value in entry.items():
                if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                    raise ValueError("Invalid event value")
                if key in ("best_drift", "best_rank") and type(value) is not int:
                    raise ValueError("Invalid event integer")
                if key != "best_drift" and value <= 0:
                    raise ValueError("Invalid event value")
                if key == "best_rank" and value > 4:
                    raise ValueError("Invalid rank")
        return obj
    except (OSError, TypeError, ValueError) as exc:
        raise ValueError(f"Could not read events: {exc}") from exc


def save_event(path: Path, legacy_path: Path, track_id: str, mode: str, race, rank: int) -> dict:
    from gullyshift.session import MODE_IDS
    from gullyshift.studio_data import valid_id
    from gullyshift.track import TRACK_IDS

    if getattr(race, "dnf", False):
        raise ValueError("Cannot save a DNF")
    if (
        (track_id not in TRACK_IDS and not valid_id(track_id))
        or mode not in MODE_IDS
        or not 1 <= rank <= 4
    ):
        raise ValueError("Invalid event")
    entries = load_events(path, legacy_path)
    entry = entries.setdefault(f"{track_id}/{mode}", {})
    values = {"best_drift": race.drift.total}
    if mode != "drift":
        values["best_time"] = race.elapsed
    if race.lap_times:
        values["best_lap"] = min(race.lap_times)
    if mode == "circuit":
        values["best_rank"] = rank
    for key, value in values.items():
        if value > 0 or key == "best_drift":
            choose = max if key == "best_drift" else min
            entry[key] = choose(entry.get(key, value), value)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
    return entry
