import json
from pathlib import Path

import pytest

from kawaii_physics_lab.core.project import Project, PhysicsGroup, SCHEMA_VERSION


def sample_project():
    return Project(
        name="MHUR test",
        model_path="character.fbx",
        groups=[PhysicsGroup(name="Hair", root_bone="hair_root", bones=["hair_root", "hair_tip"],
                             params={"damping": 0.2}, curves={"damping": [{"x": 0, "y": 0.5}]},
                             override_keys=["damping"])],
        bone_rotations={"hair_tip": [1.5, -2.0, 3.25]},
        animation_paths=["walk.fbx"],
        colliders=[{"name": "sphere", "kind": "spherical", "radius": 12},
                   {"name": "capsule", "kind": "capsule", "length": 20},
                   {"name": "plane", "kind": "planar"}],
        presets=[{"name": "Soft", "params": {"damping": 0.12}}],
        global_physics={"damping": 0.1},
        simulation_config={"fixed_timestep": 1 / 60},
        layout_state={"dock_layout": "encoded"},
        viewport_state={"camera": "three_quarter"},
        notes="private project notes",
    )


def test_project_roundtrip_preserves_all_supported_fields(tmp_path):
    original = sample_project()
    path = tmp_path / "character.kplab"
    original.save(path)
    restored = Project.load(path)
    assert restored.to_dict() == original.to_dict()
    assert restored.version == SCHEMA_VERSION


def test_legacy_v1_and_v2_group_fields_migrate_to_schema_5():
    legacy = {
        "version": 2,
        "groups": [{
            "name": "Hair",
            "params": {
                "radius": 7.0,
                "reset_bone_transform_when_bone_lost": True,
            },
        }],
    }
    restored = Project.from_dict(legacy)
    params = restored.groups[0].params
    assert restored.version == 5
    assert params["collision_radius"] == 7.0
    assert params["reset_bone_transform_when_bone_not_found"] is True
    assert restored.groups[0].override_keys == []


def test_future_project_schema_is_rejected():
    with pytest.raises(ValueError, match="newer|nueva|future|futura"):
        Project.from_dict({"version": 6, "groups": []})


@pytest.mark.parametrize("value", [None, [], "project"])
def test_non_object_project_document_is_rejected(value):
    with pytest.raises(ValueError, match="object|objeto|document"):
        Project.from_dict(value)


def test_atomic_save_failure_preserves_existing_project(tmp_path, monkeypatch):
    path = tmp_path / "valid.kplab"
    path.write_text('{"name":"previous"}', encoding="utf-8")
    before = path.read_bytes()

    def fail_replace(_source, _destination):
        raise OSError("simulated replace failure")

    monkeypatch.setattr("kawaii_physics_lab.core.project.os.replace", fail_replace)
    with pytest.raises(OSError, match="simulated"):
        sample_project().save(path)
    assert path.read_bytes() == before
    assert list(tmp_path.glob("valid.kplab.*.tmp")) == []


def test_backup_retention_keeps_latest_twenty(tmp_path):
    target = tmp_path / "character.kplab"
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    target.write_text('{"name":"current"}', encoding="utf-8")
    for index in range(23):
        backup = backup_dir / f"character_{index:02d}.kplab"
        backup.write_text(json.dumps({"name": str(index)}), encoding="utf-8")
        import os
        os.utime(backup, (index + 1, index + 1))
    sample_project().save(target, backup_dir=backup_dir)
    backups = sorted(backup_dir.glob("character_*.kplab"), key=lambda item: item.stat().st_mtime)
    assert len(backups) == 20
    assert backups[-1].name.startswith("character_")
