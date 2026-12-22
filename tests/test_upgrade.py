"""Release-candidate geometry, renderer-independent state and Studio checks."""

import copy

import pytest
from pygame import Vector2

from gullyshift.garage import Appearance
from gullyshift.gl_renderer import Mesh, vehicle_body, wheel_mesh
from gullyshift.physics import Car, Input
from gullyshift.studio_data import compile_track, read_document, validate_document
from gullyshift.studio_ui import Studio
from gullyshift.track import load_track
from gullyshift.vehicle_geometry import DIMENSIONS


def test_all_six_indexed_meshes():
    fingerprints = set()
    for i, dimensions in enumerate(DIMENSIONS):
        mesh = vehicle_body(Appearance(body=i))
        assert len(mesh.vertices) % 12 == 0
        assert len(mesh.indices) % 3 == 0
        assert max(mesh.indices) < len(mesh.vertices) // 12
        assert len(mesh.indices) >= 1000
        assert max(mesh.vertices[::12]) - min(mesh.vertices[::12]) == pytest.approx(
            dimensions.length, rel=0.02
        )
        assert max(mesh.vertices[2::12]) == pytest.approx(dimensions.height, rel=0.01)
        fingerprints.add(mesh.vertices.tobytes())
        wheel = wheel_mesh(dimensions, 0)
        assert max(wheel.indices) < len(wheel.vertices) // 12
    assert len(fingerprints) == 6


def test_mesh_rejects_degenerate_normal_without_nan():
    mesh = Mesh()
    mesh.face([(0, 0, 0), (0, 0, 0), (0, 0, 0)], (255, 0, 0))
    assert all(v == v for v in mesh.vertices)


def test_theme_and_recovery(tmp_path):
    studio = Studio(tmp_path / "tracks")
    studio.choose_theme()
    studio.choice = 2
    studio.apply_theme()
    studio.starter()
    assert studio.action("Validate") is None
    assert studio.message == "Track is valid"
    track = compile_track(studio.doc)
    assert track.theme == "islamabad_margalla"
    assert track.id.startswith("custom_")
    # Reopening uses exact autosaved draft, not a new ID.
    recovered = Studio(studio.directory)
    assert recovered.doc == studio.doc
    assert recovered.dirty
    recovered.action("Save")
    recovered.text = "Margalla Practice"
    recovered.submit()
    assert not recovered.draft_path.exists()
    path = recovered.directory / (recovered.doc["id"] + ".json")
    assert read_document(path) == recovered.doc
    bad = copy.deepcopy(recovered.doc)
    bad["theme"] = "untrusted"
    with pytest.raises(ValueError, match="theme"):
        validate_document(bad)


def test_invalid_segment_highlight_and_undo(tmp_path):
    studio = Studio(tmp_path / "tracks")
    studio.starter()
    studio.change(lambda: studio.doc["nodes"][1].update(y=400))
    studio.action("Validate")
    assert 0 in studio.invalid_segments
    studio.history()
    assert not studio.invalid_segments
    validate_document(studio.doc)


def test_reverse_wheel_rotation_is_signed():
    track = load_track()
    car = Car.at_start(track)
    car.velocity = -Vector2(1, 0).rotate_rad(car.heading) * 40
    car.wheel_phase = 3
    car.step(Input(brake=True), track)
    assert car.wheel_phase < 3
