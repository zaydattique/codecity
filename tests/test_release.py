import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from gullyshift.diagnostics import require_hardware
from gullyshift.release_check import run_check, run_package_check


def test_package_check_does_not_claim_graphics(tmp_path):
    report = tmp_path / "package.json"
    assert run_package_check(report)
    data = json.loads(report.read_text())
    assert data["passed"] and not data["graphics_passed"]
    assert data["version"] == "0.10.0"


def test_dummy_cannot_pass_graphics_gate(tmp_path):
    report = tmp_path / "report.json"
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    result = subprocess.run(
        [sys.executable, "-m", "gullyshift", "--release-check", str(report)],
        env=env,
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )
    assert result.returncode != 0
    data = json.loads(report.read_text())
    assert not data["passed"]
    assert "hardware-backed window" in data["error"]


def test_release_check_reports_missing_resources(tmp_path, monkeypatch):
    monkeypatch.setattr("gullyshift.diagnostics.resource_root", lambda: tmp_path)
    report = tmp_path / "failure.json"
    assert not run_check(report)
    data = json.loads(report.read_text())
    assert not data["passed"]
    assert "asset-manifest.json" in data["error"]


@pytest.mark.skipif(
    sys.platform == "win32", reason="Windowed error requires dismissing native dialog"
)
@pytest.mark.parametrize("override", ["software", "opengl", "auto"])
def test_launch_dummy_fails_no_fallback(tmp_path, override):
    env = dict(
        os.environ,
        SDL_VIDEODRIVER="dummy",
        SDL_AUDIODRIVER="dummy",
        GULLYSHIFT_RENDERER=override,
        LOCALAPPDATA=str(tmp_path),
    )
    result = subprocess.run(
        [sys.executable, "-m", "gullyshift", "--frames", "3"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode != 0
    log = tmp_path / "GullyShift/graphics.log"
    assert "Traceback" in log.read_text()
    assert not list(tmp_path.rglob("settings.json"))


@pytest.mark.parametrize(
    "renderer",
    ["llvmpipe", "GDI Generic", "Microsoft Basic Render Driver", "SwiftShader", "softpipe"],
)
def test_software_gl_rejected(renderer):
    ctx = SimpleNamespace(
        version_code=450,
        info={
            "GL_VENDOR": "Example",
            "GL_RENDERER": renderer,
            "GL_VERSION": "4.5",
            "GL_CONTEXT_PROFILE_MASK": 1,
        },
    )
    with pytest.raises(RuntimeError, match="Hardware OpenGL"):
        require_hardware(ctx)
