import json
import numpy as np
import pytest

from kawaii_lab.project import Project, PhysicsGroup, default_params, SCHEMA_VERSION
from kawaii_lab.physics import simulate_chain, evaluate_curve
from kawaii_lab.exporter import export_universal, export_report
from kawaii_lab.importer import load_model
import trimesh


def test_project_roundtrip_v2(tmp_path):
    group = PhysicsGroup(name="Falda", root_bone="skirt_01", bones=["skirt_01", "skirt_02"])
    group.curves["damping"] = [{"x": 0.0, "y": 0.8}, {"x": 1.0, "y": 0.3}]
    project = Project(name="Mirko", groups=[group])
    path = tmp_path / "test.kplab"
    project.save(path)
    loaded = Project.load(path)
    assert loaded.name == "Mirko"
    assert loaded.groups[0].root_bone == "skirt_01"
    assert loaded.groups[0].curves["damping"][1]["y"] == 0.3
    assert loaded.version == SCHEMA_VERSION


def test_migrates_v1_radius_and_lost_flag():
    old = {"version": 1, "name": "Old", "groups": [{"name": "Cape", "params": {
        "radius": 2.5, "reset_bone_transform_when_bone_lost": True}}]}
    loaded = Project.from_dict(old)
    params = loaded.groups[0].params
    assert params["collision_radius"] == 2.5
    assert params["reset_bone_transform_when_bone_not_found"] is True
    assert "radius" not in params


def test_solver_preserves_anchor_and_finite():
    points = np.array([[0, 0, 0], [0, 0, 1], [0, 0, 2]], dtype=float)
    out = simulate_chain(points, steps=5)
    assert np.allclose(out[0], points[0])
    assert np.isfinite(out).all()
    assert np.allclose(np.linalg.norm(np.diff(out, axis=0), axis=1), [1, 1], atol=0.08)


def test_solver_accepts_per_bone_parameter_values():
    points = np.array([[0, 0, 0], [0, 0, 1], [0, 0, 2]], dtype=float)
    out = simulate_chain(points, damping=[0.1, 0.2], stiffness=[0.1, 0.2, 0.3], steps=3)
    assert out.shape == points.shape
    assert np.isfinite(out).all()


def test_solver_rejects_bad_points():
    with pytest.raises(ValueError):
        simulate_chain([[0, 0, 0]])
    with pytest.raises(ValueError):
        simulate_chain([[0, 0, 0], [0, 0, 0]])


def test_curve_interpolation():
    points = [{"x": 0, "y": 1}, {"x": 1, "y": 0}]
    assert evaluate_curve(points, 0.5) == pytest.approx(0.5)
    assert evaluate_curve(points, -1) == pytest.approx(1.0)
    assert evaluate_curve(points, 2) == pytest.approx(0.0)


def test_export_contains_transfer_notice_and_actual_parameter_names(tmp_path):
    project = Project(name="Test", groups=[PhysicsGroup(name="Falda", root_bone="skirt_root")])
    path = tmp_path / "profile.json"
    export_universal(project, path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["target"]["plugin_version"] == "Kawaii Physics 1.11.1"
    assert data["groups"][0]["RootBone"] == "skirt_root"
    assert "CollisionRadius" in data["groups"][0]["Parameters"]
    assert "DampingCurveData" in data["groups"][0]["CurveData"]
    assert "gravity_scale" in data["groups"][0]["PreviewOnly"]
    assert "No es un asset" in data["notice"]


def test_report_export(tmp_path):
    project = Project(name="Report", groups=[PhysicsGroup(name="Cabello", root_bone="hair_root")])
    out = export_report(project, tmp_path / "report.md")
    text = out.read_text(encoding="utf-8")
    assert "KawaiiPhysics" in text
    assert "Root Bone" in text


def test_save_creates_backup_of_previous_version(tmp_path):
    project_path = tmp_path / "character.kplab"
    backup_path = tmp_path / "Backups"
    first = Project(name="First")
    first.save(project_path)
    second = Project(name="Second")
    second.save(project_path, backup_dir=backup_path)
    backups = list(backup_path.glob("character_*.kplab"))
    assert len(backups) == 1
    assert Project.load(backups[0]).name == "First"
    assert Project.load(project_path).name == "Second"


def test_glb_import_keeps_node_parent_and_instance_transform(tmp_path):
    source = trimesh.Scene()
    mesh = trimesh.creation.box()
    source.add_geometry(mesh, node_name="left_piece", geom_name="shared_mesh",
                        transform=trimesh.transformations.translation_matrix([-3, 0, 0]))
    source.add_geometry(mesh.copy(), node_name="right_piece", geom_name="shared_mesh_2",
                        transform=trimesh.transformations.translation_matrix([4, 0, 0]))
    file_path = tmp_path / "two_parts.glb"
    source.export(file_path)
    scene, actual, info, hierarchy = load_model(file_path)
    node_names = {item["name"] for item in hierarchy}
    assert "left_piece" in node_names
    assert "right_piece" in node_names
    assert all(item["parent"] for item in hierarchy)
    rendered = scene.dump(concatenate=False)
    assert len(rendered) == 2
    x_centers = sorted(float(item.bounds.mean(axis=0)[0]) for item in rendered)
    assert x_centers[0] < -2.0 and x_centers[1] > 3.0
