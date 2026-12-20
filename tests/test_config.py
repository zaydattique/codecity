import json

import pytest

from gullyshift.config import Settings, load_settings, save_settings


def test_round_trip(tmp_path):
    path = tmp_path / "nested" / "settings.json"
    assert load_settings(path) == Settings()
    settings = Settings(1, 0, 35)
    save_settings(path, settings)
    assert load_settings(path) == settings
    assert not path.with_suffix(".tmp").exists()


@pytest.mark.parametrize(
    "data",
    [
        "{",
        "[]",
        '{"resolution": true, "quality": 1, "volume": 10}',
        '{"resolution": 3, "quality": 1, "volume": 10}',
        '{"resolution": 0, "quality": 1, "volume": -1}',
        '{"resolution": 0, "quality": 1, "volume": 10, "extra": 2}',
    ],
)
def test_invalid_settings_rejected(tmp_path, data):
    path = tmp_path / "settings.json"
    path.write_text(data)
    with pytest.raises(ValueError):
        load_settings(path)


def test_invalid_save_leaves_existing_file(tmp_path):
    path = tmp_path / "settings.json"
    save_settings(path, Settings())
    with pytest.raises(ValueError):
        save_settings(path, Settings(volume=101))
    assert json.loads(path.read_text())["volume"] == 65
