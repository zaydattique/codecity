"""Validated local settings with atomic persistence."""

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from gullyshift.design import RESOLUTIONS

HIGH = 1


@dataclass
class Settings:
    resolution: int = 0
    quality: int = HIGH
    volume: int = 65
    lighting: int = 0
    rain: bool = False
    assist: bool = False
    fov: int = 1
    engine: int = 90
    effects: int = 80
    music: int = 0

    def validate(self) -> None:
        if type(self.resolution) is not int or not 0 <= self.resolution < len(RESOLUTIONS):
            raise ValueError("Invalid resolution")
        if type(self.quality) is not int or self.quality != HIGH:
            raise ValueError("Invalid graphics quality")
        if type(self.lighting) is not int or self.lighting not in (0, 1):
            raise ValueError("Invalid lighting")
        if type(self.rain) is not bool:
            raise ValueError("Invalid weather")
        if type(self.assist) is not bool:
            raise ValueError("Invalid driving assist")
        if type(self.fov) is not int or not 0 <= self.fov <= 2:
            raise ValueError("Invalid camera field of view")
        for level in (self.engine, self.effects, self.music):
            if type(level) is not int or not 0 <= level <= 100:
                raise ValueError("Invalid mix level")
        if type(self.volume) is not int or not 0 <= self.volume <= 100:
            raise ValueError("Invalid volume")


def settings_path() -> Path:
    root = Path(
        os.environ.get("LOCALAPPDATA")
        or os.environ.get("XDG_CONFIG_HOME")
        or Path.home() / ".config"
    )
    return root / "GullyShift" / "settings.json"


def load_settings(path: Path) -> Settings:
    if not path.exists():
        return Settings()
    try:
        if path.stat().st_size > 4096:
            raise ValueError("Settings file is too large")
        obj = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(obj, dict) or set(obj) not in (
            {"resolution", "quality", "volume"},
            {"resolution", "quality", "volume", "lighting", "rain"},
            {"resolution", "quality", "volume", "lighting", "rain", "assist"},
            {"resolution", "quality", "volume", "lighting", "rain", "assist", "fov"},
            set(asdict(Settings())) - {"fov"},
            set(asdict(Settings())),
        ):
            raise ValueError("Invalid settings fields")
        if type(obj["quality"]) is int and obj["quality"] in (0, 1, 2):
            obj["quality"] = HIGH
        settings = Settings(**obj)
        settings.validate()
        return settings
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError(f"Could not read settings: {exc}") from exc


def save_settings(path: Path, settings: Settings) -> None:
    settings.validate()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(asdict(settings), indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
