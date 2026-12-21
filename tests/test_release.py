import json
import os
import subprocess
import sys
from pathlib import Path

from gullyshift.release_check import run_check


def test_release_check_runs_real_demo(tmp_path):
    report = tmp_path / "report.json"
    captures = tmp_path / "captures"
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "gullyshift",
            "--release-check",
            str(report),
            "--capture-dir",
            str(captures),
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )
    assert result.returncode == 0, report.read_text() if report.exists() else result.stderr
    data = json.loads(report.read_text())
    assert data["passed"]
    assert 20 < data["demo_lap_seconds"] < 90
    assert len(data["checks"]) == 5
    for name in (
        "01-menu.png",
        "02-garage.png",
        "05-drive-1.png",
        "06-results.png",
        "07-local.png",
    ):
        assert (captures / name).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_release_check_reports_missing_resources(tmp_path, monkeypatch):
    monkeypatch.setattr("gullyshift.release_check.resource_root", lambda: tmp_path)
    report = tmp_path / "failure.json"
    assert not run_check(report)
    data = json.loads(report.read_text())
    assert not data["passed"]
    assert "Missing resource" in data["error"]


def test_demo_smoke_does_not_write_settings(tmp_path):
    env = dict(
        os.environ,
        SDL_VIDEODRIVER="dummy",
        SDL_AUDIODRIVER="dummy",
        LOCALAPPDATA=str(tmp_path),
        XDG_CONFIG_HOME=str(tmp_path),
    )
    result = subprocess.run(
        [sys.executable, "-m", "gullyshift", "--demo", "--frames", "3"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert not list(Path(tmp_path).rglob("settings.json"))
