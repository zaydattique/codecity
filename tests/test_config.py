import json

import pytest

from gullyshift.config import Settings, load_settings, save_settings


def test_round_trip(tmp_path):
    path = tmp_path / "nested" / "settings.json"
    assert load_settings(path) == Settings()
    settings = Settings(1, 1, 35)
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


@pytest.mark.parametrize("quality", (0, 1, 2))
def test_migrate_old_quality_without_reset(tmp_path, quality):
    path = tmp_path / "settings.json"
    data = {"resolution": 1, "quality": quality, "volume": 42, "lighting": 1, "rain": True}
    path.write_text(json.dumps(data))
    assert load_settings(path) == Settings(1, 1, 42, 1, True)


@pytest.mark.parametrize("quality", (0, 2))
def test_new_quality_rejected(quality):
    with pytest.raises(ValueError):
        Settings(quality=quality).validate()
