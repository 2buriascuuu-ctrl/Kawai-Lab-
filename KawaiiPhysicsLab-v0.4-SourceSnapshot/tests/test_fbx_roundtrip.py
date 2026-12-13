from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest

from kawaii_lab.importer import load_model
from kawaii_lab.animation import AnimationClip, sample_clip_local_transforms
from kawaii_lab.fbx_native import export_modified_fbx
from kawaii_lab.skin_loader import load_skinned_meshes
from kawaii_lab.skinning import compute_global_transforms, skin_vertices


@pytest.fixture(scope="module")
def fbx_fixture():
    value = os.environ.get("KPL_FBX_TEST_FILE")
    if not value:
        pytest.skip("KPL_FBX_TEST_FILE no está configurado fuera de GitHub Actions.")
    path = Path(value)
    if not path.is_file():
        pytest.fail(f"No existe el FBX de prueba: {path}")
    return path.resolve()


def test_real_fbx_import_reads_mesh_hierarchy_skin_and_animation(fbx_fixture):
    scene, actual, info, hierarchy = load_model(fbx_fixture)
    metadata = scene.metadata.get("kpl_fbx", {})

    assert actual == fbx_fixture
    assert info, "El FBX real debe producir por lo menos una malla."
    assert sum(item["vertices"] for item in info) > 0
    assert hierarchy, "Debe leerse la jerarquía de nodos."
    assert metadata.get("mesh_count", 0) > 0
    assert metadata.get("bone_count", 0) > 0, "La muestra de FBX debe contener huesos."
    assert metadata.get("weight_count", 0) > 0, "La muestra de FBX debe contener pesos de skinning."
    assert metadata.get("animation_count", 0) > 0, "La muestra de FBX debe contener animación."
    assert metadata.get("bones"), "Deben exponerse nombres y matrices de huesos."


def test_modified_fbx_export_reopens_and_preserves_skeletal_counts(fbx_fixture, tmp_path):
    bridge = os.environ.get("KPL_ASSIMP_BRIDGE_PATH")
    if not bridge:
        pytest.skip("KPL_ASSIMP_BRIDGE_PATH no está configurado fuera de la compilación Windows.")

    scene, _, _, hierarchy = load_model(fbx_fixture)
    metadata = scene.metadata["kpl_fbx"]
    bone_names = set(metadata["bones"])
    counts = {}
    for node in hierarchy:
        counts[node["name"]] = counts.get(node["name"], 0) + 1
    candidates = sorted(name for name in bone_names if counts.get(name, 0) == 1)
    assert candidates, "No se encontró un nombre de hueso único en el archivo de prueba."

    output = tmp_path / "round_trip_modified.fbx"
    target, report, detail = export_modified_fbx(
        fbx_fixture,
        output,
        {candidates[0]: [1.25, 0.0, 0.0]},
    )

    assert target.is_file()
    assert target.stat().st_size > 0
    assert report["verified"] is True
    assert report["changed_bones"] == [candidates[0]]
    exported = report["exported"]
    original = report["source"]
    for field in ("meshes", "vertices", "faces", "bones", "weights", "animations", "animation_keys", "materials", "embedded_textures", "uv_sets"):
        assert exported[field] >= original[field], f"{field} se perdió durante la exportación"
    assert detail


def test_real_animation_frame_deforms_a_skinned_mesh(fbx_fixture):
    scene, _, _, _ = load_model(fbx_fixture)
    clip_data = scene.metadata["kpl_fbx"]["animation_clips"][0]
    clip = AnimationClip.from_dict(clip_data)
    meshes, nodes = load_skinned_meshes(fbx_fixture)
    assert meshes, "El FBX de prueba debe contener al menos una malla skinneada."

    local_pose = sample_clip_local_transforms(clip, nodes, clip.duration_seconds * 0.5)
    globals_by_name = compute_global_transforms(nodes, local_overrides=local_pose)
    deformed = [skin_vertices(mesh, globals_by_name) for mesh in meshes]

    assert all(np.isfinite(vertices).all() for vertices in deformed)
    assert any(
        not np.allclose(vertices, mesh.rest_vertices, atol=1e-4)
        for mesh, vertices in zip(meshes, deformed)
    ), "El fotograma medio debe deformar al menos una malla."


def test_fbx_clip_scrubbing_updates_the_live_viewport(fbx_fixture):
    from PySide6.QtWidgets import QApplication
    from kawaii_lab.app import MainWindow
    from kawaii_lab.editor_shell import install_editor_shell

    application = QApplication.instance() or QApplication(["KawaiiPhysicsLabFbxTimelineTest"])
    window = MainWindow()
    try:
        install_editor_shell(window)
        window._show_model(fbx_fixture)
        assert window.kpl_animation_clip_selector.count() > 0
        assert window.kpl_timeline_slider.isEnabled()
        start_vertices = [
            record["vertices"].copy() for record in window.viewer._mesh_records
        ]

        frame = max(1, window.kpl_timeline_slider.maximum() // 2)
        window.kpl_timeline_slider.setValue(frame)

        assert any(
            not np.allclose(before, record["vertices"], atol=1e-5)
            for before, record in zip(start_vertices, window.viewer._mesh_records)
        ), "Scrubbing debe actualizar los vértices del viewport."
    finally:
        window.close()
