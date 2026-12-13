from types import SimpleNamespace as NS
import numpy as np
import pytest

from kawaii_physics_lab.io.fbx_importer import FBXImportError, import_fbx


def raw_scene():
    bone = NS(name="Root", node_name="Root", armature_name="Armature",
              offset_matrix=np.eye(4), weight_vertex_ids=np.array([0, 1, 2], dtype=np.uint32),
              weights=np.array([0.2, 0.5, 1.0], dtype=np.float32))
    mesh = NS(name="Body", vertices=np.array([[0,0,0],[1,0,0],[0,1,0]], np.float32),
              indices=np.array([0,1,2], np.uint32), material_index=0, normals=None,
              tangents=None, bitangents=None, texcoords=[], colors=[], bones=[bone])
    root = NS(name="Root", transformation=np.eye(4), mesh_indices=[0], children=[])
    return NS(root_node=root, meshes=[mesh], materials=[{"NAME":"BodyMat"}], animations=[])


def test_import_fbx_preserves_skeletal_mesh_and_flags(tmp_path, monkeypatch):
    import assimp_py
    path = tmp_path / "fixture.fbx"
    path.write_bytes(b"fake")
    raw = raw_scene()
    calls = []
    monkeypatch.setattr(assimp_py, "import_file", lambda filename, flags: (calls.append((filename, flags)) or raw))
    result = import_fbx(path)
    assert result.meshes[0].vertices.shape == (3, 3)
    assert result.meshes[0].bones[0].weights.tolist() == pytest.approx([0.2, 0.5, 1.0])
    assert result.meshes[0].bones[0].node_name == "Root"
    assert calls[0][1] == (assimp_py.Process_Triangulate | assimp_py.Process_ValidateDataStructure | assimp_py.Process_PopulateArmatureData)
    assert not (calls[0][1] & assimp_py.Process_LimitBoneWeights)


def test_import_fbx_rejects_wrong_extension_and_missing_file(tmp_path):
    with pytest.raises(FBXImportError, match="does not exist"):
        import_fbx(tmp_path / "missing.fbx")
    other = tmp_path / "model.obj"
    other.write_text("x")
    with pytest.raises(FBXImportError, match="Expected an .fbx"):
        import_fbx(other)


def test_import_fbx_rejects_invalid_indices(tmp_path, monkeypatch):
    import assimp_py
    path = tmp_path / "bad.fbx"
    path.write_bytes(b"x")
    raw = raw_scene()
    raw.meshes[0].indices = np.array([0, 1, 99], np.uint32)
    monkeypatch.setattr(assimp_py, "import_file", lambda *_: raw)
    with pytest.raises(FBXImportError, match="missing vertex"):
        import_fbx(path)


def test_animation_with_zero_tick_rate_is_treated_as_seconds(tmp_path, monkeypatch):
    import assimp_py
    path = tmp_path / "anim.fbx"
    path.write_bytes(b"x")
    raw = raw_scene()
    channel = NS(node_name="Root", position_key_times=np.array([0., 1.]),
                 position_key_values=np.array([[0,0,0],[1,0,0]], np.float32).reshape(-1),
                 rotation_key_times=np.array([], np.float64), rotation_key_values=np.array([], np.float32),
                 scaling_key_times=np.array([], np.float64), scaling_key_values=np.array([], np.float32))
    raw.animations = [NS(name="Walk", duration=1., ticks_per_second=0., channels=[channel])]
    monkeypatch.setattr(assimp_py, "import_file", lambda *_: raw)
    result = import_fbx(path)
    assert result.animations[0].ticks_per_second == 1.0
    assert result.animations[0].duration == 1.0
    assert "unspecified ticks_per_second" in result.warnings[0]
