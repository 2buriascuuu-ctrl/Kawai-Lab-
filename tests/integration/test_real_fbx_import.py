import os
from pathlib import Path
import pytest

from kawaii_physics_lab.io.fbx_importer import import_fbx


def test_real_fbx_fixture_imports():
    fixture = os.environ.get("KPL_TEST_FBX")
    if not fixture:
        pytest.skip("Set KPL_TEST_FBX to an actual Blender-exported FBX fixture.")
    scene = import_fbx(Path(fixture))
    assert scene.meshes
    assert scene.root_node.name
    assert sum(len(mesh.vertices) for mesh in scene.meshes) > 0
