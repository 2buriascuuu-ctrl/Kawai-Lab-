import numpy as np
import pytest

from kawaii_lab.skinning import (
    build_skinned_mesh,
    compute_global_transforms,
    euler_to_matrix,
    skin_normals,
    skin_vertices,
)


def two_bone_bar():
    nodes = [
        {"name": "Root", "parent": "", "local_transform": np.eye(4).tolist()},
        {"name": "Child", "parent": "Root", "local_transform": np.eye(4).tolist()},
    ]
    vertices = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0]], dtype=float)
    faces = np.array([[0, 1, 2]])
    bones = [
        ("Root", np.eye(4), [0, 1, 2], [1.0, 0.5, 0.5]),
        ("Child", np.eye(4), [1, 2], [0.5, 0.5]),
    ]
    normals = np.array([[1, 0, 0]] * 3, dtype=float)
    return nodes, build_skinned_mesh("bar", vertices, faces, bones, normals=normals)


def test_lbs_bind_pose_and_rotation():
    nodes, mesh = two_bone_bar()
    identity = compute_global_transforms(nodes)
    assert np.allclose(skin_vertices(mesh, identity), mesh.rest_vertices)
    transformed = compute_global_transforms(nodes, {"Root": (0, 0, 90)})
    result = skin_vertices(mesh, transformed)
    assert np.isfinite(result).all()
    assert not np.allclose(result, mesh.rest_vertices)


def test_normals_are_normalized_after_skinning():
    nodes, mesh = two_bone_bar()
    transformed = compute_global_transforms(nodes, {"Root": (0, 0, 90)})
    normals = skin_normals(mesh, transformed)
    assert np.allclose(np.linalg.norm(normals, axis=1), 1.0)


def test_all_influences_are_kept_and_weights_normalized():
    bones = [(f"Bone{i}", np.eye(4), [0], [i + 1.0]) for i in range(8)]
    mesh = build_skinned_mesh("test", [[0, 0, 0]], [], bones)
    assert mesh.joint_indices.shape[1] == 8
    assert mesh.joint_weights[0].sum() == pytest.approx(1.0)
    assert mesh.joint_weights[0, -1] == pytest.approx(8 / 36)


def test_unweighted_vertices_and_mesh_without_bones_remain_unchanged():
    verts = np.array([[0, 0, 0], [2, 3, 4]], dtype=float)
    no_bones = build_skinned_mesh("static", verts, [[0, 1, 1]], [])
    assert np.allclose(skin_vertices(no_bones, {}), verts)
    nodes, _ = two_bone_bar()
    mesh = build_skinned_mesh("partial", verts, [[0, 1, 1]], [("Root", np.eye(4), [0], [1.0])])
    result = skin_vertices(mesh, compute_global_transforms(nodes, {"Root": (0, 0, 90)}))
    assert np.allclose(result[1], verts[1])


def test_invalid_weights_indices_matrices_and_lengths_are_rejected():
    with pytest.raises(ValueError):
        build_skinned_mesh("bad", [[0, 0, 0]], [], [("B", np.eye(4), [0], [-1.0])])
    with pytest.raises(ValueError):
        build_skinned_mesh("bad", [[0, 0, 0]], [], [("B", np.eye(4), [0], [])])
    with pytest.raises(ValueError):
        build_skinned_mesh("bad", [[0, 0, 0]], [], [("B", np.zeros((3, 3)), [0], [1.0])])
    with pytest.raises(ValueError):
        build_skinned_mesh("bad", [[0, 0, 0]], [[0, 1, 1]], [])


def test_duplicate_nodes_and_hierarchy_cycles_fail():
    nodes, mesh = two_bone_bar()
    with pytest.raises(ValueError):
        compute_global_transforms(nodes + [dict(nodes[0])])
    cyclic = [
        {"name": "A", "parent": "B", "local_transform": np.eye(4).tolist()},
        {"name": "B", "parent": "A", "local_transform": np.eye(4).tolist()},
    ]
    with pytest.raises(ValueError):
        compute_global_transforms(cyclic)


def test_euler_matrix_matches_viewer_convention():
    pytest.importorskip("pyqtgraph")
    from kawaii_lab.viewer import ModelViewer
    for euler in [(10, 20, 30), (-90, 0, 45), (0, 180, -170)]:
        assert np.allclose(euler_to_matrix(euler), ModelViewer._rotation_matrix(euler))


def test_bone_rotation_overrides_apply_to_animated_local_transforms():
    nodes = [{"name": "Root", "parent": "", "local_transform": np.eye(4).tolist()}]
    animated_local = np.eye(4)
    animated_local[:3, 3] = [1.0, 0.0, 0.0]

    pose = compute_global_transforms(
        nodes,
        rotation_overrides={"Root": (0.0, 0.0, 90.0)},
        local_overrides={"Root": animated_local},
    )["Root"]

    assert np.allclose(pose[:3, 3], [1.0, 0.0, 0.0])
    assert np.allclose(pose[:3, :3], euler_to_matrix((0, 0, 90))[:3, :3])


def test_real_skinned_model_roundtrip_if_fixture_is_available():
    import os
    from pathlib import Path

    model = os.environ.get("KPL_FBX_SOURCE_GLB") or os.environ.get("KPL_SKIN_TEST_FILE")
    if not model or not Path(model).is_file():
        pytest.skip("No se proporcionó un modelo de prueba skinneado.")
    from kawaii_lab.skin_loader import load_skinned_meshes

    meshes, nodes = load_skinned_meshes(model)
    assert meshes
    bind_pose = compute_global_transforms(nodes)
    for mesh in meshes:
        weighted = mesh.joint_weights.sum(axis=1) > 0
        assert np.allclose(mesh.joint_weights.sum(axis=1)[weighted], 1.0)
        assert np.allclose(skin_vertices(mesh, bind_pose), mesh.rest_vertices, atol=1e-4)
