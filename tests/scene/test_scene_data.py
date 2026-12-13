import numpy as np
import pytest

from kawaii_physics_lab.scene import BoneData, ImportedScene, MaterialData, MeshData, NodeData


def mesh(**kwargs):
    defaults = dict(name="Body", vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
                    faces=[[0, 1, 2]], material_index=0)
    defaults.update(kwargs)
    return MeshData(**defaults)


def test_mesh_arrays_are_owned_contiguous_and_read_only():
    source = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float32)
    result = mesh(vertices=source)
    source[0, 0] = 99
    assert result.vertices[0, 0] == 0
    assert result.vertices.flags.c_contiguous and not result.vertices.flags.writeable


def test_rejects_non_finite_vertices_and_out_of_range_faces():
    with pytest.raises(ValueError, match="finite"):
        mesh(vertices=[[0, 0, 0], [float("nan"), 0, 0], [0, 1, 0]])
    with pytest.raises(ValueError, match="missing vertex"):
        mesh(faces=[[0, 1, 3]])


def test_bone_weights_are_sparse_and_validated():
    bone = BoneData("Hair", "Hair", "Root", np.eye(4), [0, 2], [0.25, 0.75])
    assert bone.vertex_ids.tolist() == [0, 2]
    assert not bone.weights.flags.writeable
    with pytest.raises(ValueError, match="non-negative"):
        BoneData("Bad", "Bad", None, np.eye(4), [0], [-0.1])


def test_scene_validates_mesh_and_material_references():
    root = NodeData("Root", np.eye(4), (0,))
    with pytest.raises(ValueError, match="missing material"):
        ImportedScene("x.fbx", root, (mesh(material_index=1),), (MaterialData("M"),), (), "Assimp", "1")
    with pytest.raises(ValueError, match="missing mesh"):
        ImportedScene("x.fbx", NodeData("Root", np.eye(4), (4,)), (mesh(),), (MaterialData("M"),), (), "Assimp", "1")
