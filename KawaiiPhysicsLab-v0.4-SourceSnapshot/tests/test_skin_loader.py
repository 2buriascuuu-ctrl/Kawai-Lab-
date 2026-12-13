from types import SimpleNamespace

import numpy as np

from kawaii_lab.skin_loader import load_skinned_meshes


def test_missing_optional_normals_do_not_abort_fbx_skin_loading(monkeypatch, tmp_path):
    root = SimpleNamespace(
        name="Root",
        transformation=np.eye(4),
        mesh_indices=[0],
        children=[],
    )
    bone = SimpleNamespace(
        name="Root",
        node_name="Root",
        offset_matrix=np.eye(4),
        num_weights=3,
        weight_vertex_ids=np.asarray([0, 1, 2], dtype=np.uint32).tobytes(),
        weights=np.asarray([1.0, 1.0, 1.0], dtype=np.float32).tobytes(),
    )
    mesh = SimpleNamespace(
        name="Body",
        vertices=np.asarray(
            [[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float32
        ).tobytes(),
        indices=np.asarray([0, 1, 2], dtype=np.uint32).tobytes(),
        normals=None,
        bones=[bone],
    )
    imported_scene = SimpleNamespace(root_node=root, meshes=[mesh])
    fake_assimp = SimpleNamespace(
        Process_Triangulate=1,
        Process_ValidateDataStructure=2,
        Process_PopulateArmatureData=4,
        import_file=lambda _path, _flags: imported_scene,
    )
    monkeypatch.setitem(__import__("sys").modules, "assimp_py", fake_assimp)
    source_path = tmp_path / "character.fbx"
    source_path.write_bytes(b"fixture")

    meshes, nodes = load_skinned_meshes(source_path)

    assert len(meshes) == 1
    assert meshes[0].rest_normals is None
    assert np.allclose(meshes[0].joint_weights.sum(axis=1), 1.0)
    assert nodes[0]["name"] == "Root"
