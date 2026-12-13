from kawaii_lab.project import Project


def test_bone_rotation_overrides_survive_project_roundtrip(tmp_path):
    project = Project(
        name="MHUR test",
        model_path="character.fbx",
        bone_rotations={"hair_tip_03": [1.5, -2.0, 3.25]},
        animation_paths=["walk.fbx"],
    )
    path = tmp_path / "character.kplab"
    project.save(path)
    restored = Project.load(path)
    assert restored.bone_rotations == {"hair_tip_03": [1.5, -2.0, 3.25]}
    assert restored.animation_paths == ["walk.fbx"]


def test_legacy_project_without_bone_rotation_field_migrates():
    legacy = {
        "version": 2,
        "name": "Legacy project",
        "model_path": "",
        "groups": [],
    }
    restored = Project.from_dict(legacy)
    assert restored.bone_rotations == {}
    assert restored.version == 5
    assert restored.animation_paths == []


def test_legacy_group_migrates_override_keys_field():
    from kawaii_lab.project import Project

    restored = Project.from_dict({
        "version": 4,
        "name": "Legacy group",
        "groups": [{
            "name": "Hair",
            "root_bone": "Hair1",
            "bones": ["Hair1", "Hair2"],
            "exclude_bones": [],
            "params": {"damping": 0.25},
            "curves": {},
        }],
    })
    assert restored.version == 5
    assert restored.groups[0].override_keys == []


def test_project_persists_colliders_presets_simulation_and_layout(tmp_path):
    project = Project(
        name="MHUR physics",
        colliders=[
            {
                "name": "Skirt sphere",
                "kind": "spherical",
                "enabled": True,
                "driving_bone": "pelvis",
                "offset_location": [0, 0, -10],
                "offset_rotation": [0, 0, 0],
                "radius": 12,
            }
        ],
        presets=[{"name": "Hair soft", "params": {"damping": 0.12}}],
        global_physics={"damping": 0.1, "stiffness": 0.05},
        simulation_config={
            "fixed_timestep": 1 / 60,
            "world_collision": True,
            "ignore_self_collision": False,
        },
        layout_state={"dock_layout": "base64-placeholder"},
        viewport_state={"camera_view": "three_quarter"},
    )
    path = tmp_path / "complex.kplab"
    project.save(path)
    restored = Project.load(path)
    assert restored.colliders[0]["radius"] == 12
    assert restored.presets[0]["name"] == "Hair soft"
    assert restored.global_physics["damping"] == 0.1
    assert restored.simulation_config["world_collision"] is True
    assert restored.layout_state["dock_layout"] == "base64-placeholder"
    assert restored.viewport_state["camera_view"] == "three_quarter"
