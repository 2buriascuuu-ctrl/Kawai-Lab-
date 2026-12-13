import json
from types import SimpleNamespace as NS

import numpy as np

from kawaii_physics_lab.core.animation import AnimationClip, AnimationTrack, KeySeries
from kawaii_physics_lab.io.diagnostics import build_fbx_report, main
from kawaii_physics_lab.scene import BoneData, ImportedScene, MaterialData, MeshData, NodeData


def sample_scene() -> ImportedScene:
    bone = BoneData(
        "Root", "Root", "Armature", np.eye(4),
        np.array([0, 1, 1], dtype=np.uint32),
        np.array([0.5, 0.25, 0.75], dtype=np.float32),
    )
    mesh = MeshData(
        "Body", np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float32),
        np.array([[0, 1, 2]], dtype=np.uint32), 0,
        texcoords=(np.zeros((3, 2), dtype=np.float32),),
        bones=(bone,),
    )
    track = AnimationTrack(
        "Root",
        KeySeries((0.0, 1.0), ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))),
        None,
        None,
    )
    clip = AnimationClip("Move", 1.0, 1.0, (track,))
    root = NodeData("Root", np.eye(4), (0,), (NodeData("Spine", np.eye(4)),))
    return ImportedScene(
        "character.fbx", root, (mesh,), (MaterialData("BodyMaterial"),),
        (clip,), "Assimp", "6.0.5", ("fixture warning",),
    )


def test_build_fbx_report_counts_scene_content():
    report = build_fbx_report(sample_scene())

    assert report["nodes"]["count"] == 2
    assert report["meshes"]["count"] == 1
    assert report["meshes"]["with_geometry"] == 1
    assert report["geometry"]["vertices"] == 3
    assert report["geometry"]["triangles"] == 1
    assert report["skeleton"]["bones"] == 1
    assert report["skeleton"]["weight_influences"] == 3
    assert report["materials"]["count"] == 1
    assert report["geometry"]["uv_channels"] == 1
    assert report["animations"]["count"] == 1
    assert report["animations"]["clips"][0]["tracks"] == 1
    assert report["warnings"] == ["fixture warning"]


def test_build_fbx_report_separates_empty_meshes():
    scene = sample_scene()
    empty = MeshData("Empty", np.empty((0, 3), dtype=np.float32),
                     np.empty((0, 3), dtype=np.uint32), 0)
    scene = ImportedScene(
        scene.source_path, scene.root_node, scene.meshes + (empty,),
        scene.materials, scene.animations, scene.importer_name,
        scene.importer_version, scene.warnings,
    )

    report = build_fbx_report(scene)

    assert report["meshes"]["count"] == 2
    assert report["meshes"]["with_geometry"] == 1
    assert report["meshes"]["empty"] == ["Empty"]


def test_diagnostics_cli_writes_json_report(tmp_path, monkeypatch, capsys):
    from kawaii_physics_lab.io import diagnostics

    fbx = tmp_path / "character.fbx"
    fbx.write_bytes(b"fixture")
    output = tmp_path / "report.json"
    monkeypatch.setattr(diagnostics, "import_fbx", lambda _path: sample_scene())

    assert main([str(fbx), "--output", str(output)]) == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["source"].endswith("character.fbx")
    assert report["geometry"]["triangles"] == 1
    assert capsys.readouterr().out == ""
