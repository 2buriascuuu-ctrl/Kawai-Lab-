# FBX import pipeline

## Supported runtime and dependency

- Python 3.12 or newer.
- `assimp-py==1.2.0` (Assimp 6.0.5).
- FBX is the supported interchange format for this import path.

Install the project and development tools:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## Import API

```python
from kawaii_physics_lab.io import import_fbx

scene = import_fbx(r"C:\models\character.fbx")
print(len(scene.meshes), len(scene.materials))
for mesh in scene.meshes:
    print(mesh.name, len(mesh.vertices), len(mesh.faces), len(mesh.bones))
```

The importer preserves mesh-local positions, triangle indices, optional normals/tangents/bitangents, UV and color channels, material properties and texture references, node hierarchy and local transforms, bone offset matrices, sparse per-bone vertex IDs/weights, and animation channels. Assimp buffers are copied into owned NumPy arrays.

No bone influence cap is enabled. Original weights are not silently truncated or normalized. Bone binding uses Assimp's populated node name or an exact unique node-name match. Ambiguous or missing bindings are not guessed.

## Coordinate and animation conventions

Assimp's 4x4 local transforms are retained as 4x4 row-major numeric matrices. Vertex positions remain in mesh-local coordinates. The importer does not silently flip UVs, winding, handedness, axes or units.

Assimp reports `ticks_per_second == 0` when the FBX does not specify a tick rate; assimp-py documents that animation duration is then in seconds. KPL stores such clips with a neutral 1 tick/second time base and adds a warning that the source tick rate was unspecified. This is not a claim that the source FBX used 1 FPS.

## Validation

Synthetic importer tests run in CI. To test a real FBX locally:

```powershell
$env:KPL_TEST_FBX = "C:\path\to\blender-exported-character.fbx"
pytest tests/integration/test_real_fbx_import.py -q
```

Compare Blender and KPL node hierarchy, meshes, vertices, triangles, material slots, UV channels, bones, bind/offset matrices, skin influences and animation clip/key counts. Test a small Blender FBX first, then the actual Tsuyu FBX. Viewport appearance alone is not proof of correct skinning or transforms.

## Current limitations

This stage imports and validates scene data only. It does not yet provide FBX export, round-trip guarantees, viewport rendering, GPU skinning, animation retargeting, physics simulation, Unreal asset generation or automatic Unreal Editor integration. Embedded texture extraction and advanced FBX features require separate fixtures and explicit tests. Synthetic tests are not evidence that every real-world FBX works.