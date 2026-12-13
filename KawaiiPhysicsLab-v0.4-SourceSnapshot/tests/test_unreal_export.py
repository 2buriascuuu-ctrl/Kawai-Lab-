import ast
import json

import pytest

from kawaii_lab.project import PhysicsGroup, Project
from kawaii_lab.exporter import export_report, export_universal
from kawaii_lab.unreal_export import (
    ExportError,
    build_node_exports,
    export_unreal_package,
    get_profile,
)
from kawaii_lab.unreal_export import ue_text as ue


def test_authoring_defaults_match_kawaii_1_11_1_header():
    params = PhysicsGroup().params
    assert params["damping"] == 0.1
    assert params["stiffness"] == 0.05
    assert params["world_damping_location"] == 0.8
    assert params["world_damping_rotation"] == 0.8
    assert params["collision_radius"] == 3.0
    assert params["teleport_distance_threshold"] == 300.0
    assert params["teleport_rotation_threshold"] == 10.0
    assert params["gravity_x"] == params["gravity_y"] == params["gravity_z"] == 0.0
    assert params["wind_scale"] == 1.0


def sample_project(**params):
    group = PhysicsGroup(
        name="Hair",
        root_bone="hair_01",
        exclude_bones=["hair_tip"],
        bones=["hair_01", "hair_02"],
    )
    group.params.update(params)
    return Project(name="KPL_Test", groups=[group])


@pytest.mark.parametrize("profile_id", ["kawaii_1_22", "kawaii_1_11"])
def test_emitted_properties_exist_in_selected_profile(profile_id):
    profile = get_profile(profile_id)
    project = sample_project(target_frame_rate=90, teleport_distance_threshold=250)
    project.groups[0].curves["damping"] = [{"x": 0, "y": 1}, {"x": 1, "y": 0.4}]
    node = build_node_exports(project, profile)[0]
    assert set(node.properties) <= profile.node_properties
    settings_fields = {item.split("=")[0] for item in node.properties["PhysicsSettings"].strip("()").split(",")}
    assert settings_fields <= profile.physics_settings_properties


def test_parameter_mapping_and_preview_only_reporting():
    params = {
        "damping": 0.25,
        "collision_radius": 2.5,
        "gravity_x": 10.0,
        "gravity_y": -20.0,
        "gravity_z": -980.0,
        "wind_enabled": True,
        "wind_scale": 1.5,
        "warm_up_frames": 4,
    }
    node = build_node_exports(sample_project(**params), get_profile("kawaii_1_22"))[0]
    assert "Damping=0.25" in node.properties["PhysicsSettings"]
    assert "Radius=2.5" in node.properties["PhysicsSettings"]
    assert node.properties["Gravity"] == "(X=10,Y=-20,Z=-980)"
    assert node.properties["bEnableWind"] == "True"
    assert node.properties["WindScale"] == "1.5"
    assert node.properties["WarmUpFrames"] == "4"
    skipped = {key for key, _ in node.skipped}
    assert "gravity_scale" in skipped
    assert not {"wind_enabled", "wind_scale", "warm_up_frames"} & skipped


def test_legacy_profile_reports_only_unsupported_warmup():
    node = build_node_exports(
        sample_project(
            gravity_x=12.0,
            gravity_z=-980.0,
            wind_enabled=True,
            wind_scale=2.0,
            warm_up_frames=4,
        ),
        get_profile("kawaii_1_11"),
    )[0]
    assert node.properties["Gravity"] == "(X=12,Y=0,Z=-980)"
    assert node.properties["bEnableWind"] == "True"
    assert node.properties["WindScale"] == "2"
    assert "WarmUpFrames" not in node.properties
    warmup_skip = next(reason for key, reason in node.skipped if key == "warm_up_frames")
    assert "WarmUpFrames no existe" in warmup_skip


def test_plugin_teleport_defaults_can_be_exported_as_explicit_zero():
    node = build_node_exports(
        sample_project(teleport_distance_threshold=0, teleport_rotation_threshold=0),
        get_profile("kawaii_1_11"),
    )[0]
    assert node.properties["TeleportDistanceThreshold"] == "0"
    assert node.properties["TeleportRotationThreshold"] == "0"


def test_spherical_capsule_and_world_collision_are_exported(tmp_path):
    project = sample_project()
    project.colliders = [
        {
            "name": "Head",
            "kind": "spherical",
            "enabled": True,
            "driving_bone": "head",
            "offset_location": [0, 0, 5],
            "offset_rotation": [0, 0, 0],
            "radius": 8,
            "limit_type": "Outer",
        },
        {
            "name": "Skirt",
            "kind": "capsule",
            "enabled": True,
            "driving_bone": "pelvis",
            "offset_location": [0, 0, -20],
            "offset_rotation": [0, 90, 0],
            "radius": 10,
            "length": 40,
        },
    ]
    project.simulation_config = {
        "world_collision": True,
        "ignore_self_collision": False,
    }
    node = build_node_exports(project, get_profile("kawaii_1_11"))[0]
    assert "SphericalLimits" in node.properties
    assert "CapsuleLimits" in node.properties
    assert node.properties["bAllowWorldCollision"] == "True"
    assert node.properties["bIgnoreSelfComponent"] == "False"


def test_universal_export_uses_plugin_names_and_vector_gravity(tmp_path):
    project = sample_project(
        gravity_x=1.0,
        gravity_y=-2.0,
        gravity_z=-980.0,
        wind_enabled=True,
        wind_scale=1.5,
    )
    json_path = export_universal(project, tmp_path / "profile.json")
    group = json.loads(json_path.read_text(encoding="utf-8"))["groups"][0]
    assert group["Parameters"]["Gravity"] == {"X": 1.0, "Y": -2.0, "Z": -980.0}
    assert group["Parameters"]["bEnableWind"] is True
    assert group["Parameters"]["WindScale"] == 1.5
    assert not {"gravity_x", "gravity_y", "gravity_z"} & set(group["Parameters"])
    assert group["PreviewOnly"] == {"gravity_scale": 1.0}

    report_path = export_report(project, tmp_path / "profile.md")
    report = report_path.read_text(encoding="utf-8")
    assert "| Gravity | (X=1.0, Y=-2.0, Z=-980.0) |" in report
    assert "| bEnableWind | True |" in report


def test_invalid_data_is_rejected():
    with pytest.raises(ExportError):
        build_node_exports(sample_project(damping=float("nan")), get_profile("kawaii_1_22"))
    with pytest.raises(ExportError):
        build_node_exports(sample_project(damping=1.01), get_profile("kawaii_1_22"))
    with pytest.raises(ExportError):
        build_node_exports(Project(name="empty", groups=[]), get_profile("kawaii_1_22"))


def test_bone_name_escaping_and_control_validation():
    assert ue.bone_ref('a"b\\c') == '(BoneName="a\\"b\\\\c")'
    with pytest.raises(ValueError):
        ue.bone_ref("line\nbreak")


def test_package_contains_valid_json_script_and_guide(tmp_path):
    files = export_unreal_package(sample_project(damping=0.3), tmp_path, "kawaii_1_22", "/Game/ABP_Test")
    assert set(files) == {"json", "script", "guide"}
    data = json.loads(files["json"].read_text(encoding="utf-8"))
    assert data["profile"]["plugin_version"] == "1.22.0"
    assert "AnimNode_KawaiiPhysics.h" in data["profile"]["source_files"][0]
    script = files["script"].read_text(encoding="utf-8")
    ast.parse(script)
    namespace = {}
    declarations = "\n".join(
        line for line in script.splitlines()
        if line.startswith(("GROUPS", "ANIM_BP_PATH"))
    )
    exec("import json\n" + declarations, namespace)
    assert namespace["ANIM_BP_PATH"] == "/Game/ABP_Test"
    assert "not been executed inside Unreal Engine" in files["guide"].read_text(encoding="utf-8")


def test_legacy_profile_has_no_python_script(tmp_path):
    files = export_unreal_package(sample_project(), tmp_path, "kawaii_1_11")
    assert set(files) == {"json", "guide"}
    with pytest.raises(ValueError):
        get_profile("unknown_profile")
