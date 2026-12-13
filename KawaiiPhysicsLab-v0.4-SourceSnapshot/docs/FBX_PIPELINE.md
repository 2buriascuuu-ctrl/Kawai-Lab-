# FBX Pipeline

## Implemented

- Rigged FBX, GLB and glTF import through Assimp/trimesh.
- Mesh geometry, node hierarchy, bone metadata, UV sets and material records.
- Skin influences and offset matrices for CPU linear-blend skinning.
- Scene instance transforms and repeated mesh instances.
- External diffuse texture sampling for lightweight viewport preview.
- Animation clip metadata and independent compatible clip import.
- Import report with mesh, vertex, face, bone, weight, UV and animation totals.
- OpenGL viewport uses PyQtGraph's registered shaded-mesh program; meshes
  without texture/material data use a solid fallback surface.
- Modified FBX export through the native Assimp bridge and structural round-trip
  verification.

## Known limitations

- Embedded `*N` FBX textures are not reliably exposed by `assimp_py`.
- The lightweight preview bakes external diffuse maps into vertex colors. It is
  not a production PBR texture/shader implementation.
- A UI test can validate that mesh items are constructed, but a real GPU-backed
  Windows smoke test with the user's FBX is still required to validate driver,
  scale and actual material appearance.
- UV and material data can be preserved by the native export bridge where Assimp
  supports the source format.
- Independent animation import currently requires exact node-name compatibility.
- Duplicate bone names must be avoided or disambiguated with stable hierarchy IDs
  before export.
