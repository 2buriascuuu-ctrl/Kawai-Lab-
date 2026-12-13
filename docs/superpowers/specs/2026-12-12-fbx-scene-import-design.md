# FBX scene import integration design

Date: 2026-12-12
Repository: `2buriascuuu-ctrl/Kawai-Lab-`
Working branch: `feature/fbx-scene-import`
Target: Windows desktop, Blender FBX -> Kawaii Physics Lab -> Unreal Engine 4.27 / Kawaii Physics 1.11.1.

## Intent

Add a real, inspectable FBX import boundary that returns a validated scene document containing mesh geometry, node hierarchy, skeleton/bind data, per-vertex skin influences, material/texture references and animation channels. This stage is import-only. It must not claim FBX export, viewport rendering, skinning display or Unreal asset generation.

## Evidence-led dependency decision

Use `assimp-py==1.2.0` as the first supported importer adapter. Its upstream release notes expose `mesh.bones`, per-bone vertex weight memoryviews, `bone.offset_matrix`, `bone.node_name` / `armature_name` with `Process_PopulateArmatureData`, and `scene.animations` with node animation channels. It bundles Assimp 6.0.5 and provides Windows x86-64 wheels for CPython 3.12–3.14. Version 1.2.0 requires Python >=3.12; v1.1.0 supports older Python but does not expose the skeletal animation data required here. Therefore this integration raises the supported runtime floor to Python 3.12 rather than silently degrading skinned-character support on Python 3.11.

Sources:
- https://github.com/ranjian0/assimp_py/releases/tag/v1.2.0
- https://github.com/ranjian0/assimp_py
- https://github.com/assimp/assimp-docs/blob/master/source/usage/use_the_lib.rst
- https://github.com/assimp/assimp-docs/blob/master/source/usage/animations.rst

## Architecture

- `kawaii_physics_lab.io.fbx_importer`: lazy-loads `assimp_py`, calls `import_file` with triangulation, bone-weight limiting only if it does not discard source influences (default plan: do not cap influences), and `Process_PopulateArmatureData`; translates library errors into actionable `FBXImportError`.
- `kawaii_physics_lab.scene`: dependency-free immutable records for node tree, mesh buffers, material references, skeleton/bone bindings and imported scene metadata.
- Keep imported geometry arrays contiguous, finite and explicitly shaped. Retain every influence delivered by Assimp; do not silently truncate to four. Record raw weight sums and offer normalized preview weights as a derived representation only.
- Preserve mesh-to-node associations and local transforms. Do not pre-transform vertices, guess axes, flip winding/UVs, or change units without explicit user settings.
- Preserve bone offset matrices and node/armature names. Ambiguous or missing bone-to-node resolution is an error or an explicit unresolved binding, never a guessed match.
- Read UVs, normals, tangents, colors, faces, material indices and material texture references when present. Embedded texture extraction is best-effort and remains a separately tested capability.
- Reuse the Stage 1 animation clip records through an explicit adapter for Assimp 1.2.0 memoryview key arrays. Treat zero ticks-per-second as unknown and retain the source value; do not infer FPS.
- Do not import PySide6/OpenGL in the scene or importer packages. UI integration comes later.

## Data integrity and failure policy

- Reject empty/unreadable files, failed Assimp scene loads, scenes without meshes, malformed vertex/index arrays, non-finite transforms/geometry/weights, invalid vertex references, negative weights, and impossible node/mesh references.
- Validate weight indices against mesh vertex count; preserve zero-weight vertices explicitly.
- Preserve source FBX path, importer/version metadata, mesh/node counts and warnings.
- Report unsupported channels/features instead of silently discarding them.
- Assimp matrices are row-major in memory; convert once at the adapter boundary and document the internal convention. The import adapter must have unit tests for translation and hierarchy multiplication so transpose errors are caught.

## Test strategy

1. Adapter unit tests against small duck-typed Assimp 1.2.0-shaped scene fixtures, covering static mesh, UVs, normals, branching nodes, multiple meshes/material slots, skeleton bindings, non-uniform weights, multiple animation clips, malformed arrays and missing optional channels.
2. A real-FBX integration test is opt-in via `KPL_TEST_FBX`; it must import an actual file and assert non-zero geometry, node hierarchy, material/UV data and (for a skinned fixture) bones and weights.
3. CI installs the exact supported Assimp wheel on Windows and Linux Python 3.12/3.13 and runs adapter tests. Real user assets are not committed.
4. Record a manual Windows acceptance procedure using a simple Blender-exported FBX and the user's Tsuyu FBX. Capture counts and compare them to Blender's source data.

## Non-goals

- FBX export/round-trip in this stage. Assimp's FBX exporter has documented limitations around identical-position skinning vertices and incomplete blendshape weight export; export must be a separate loss-audited stage.
- No viewport drawing, GPU upload, CPU skinning preview, retargeting, root-motion extraction, clip blending or physics solver.
- No automatic conversion to Unreal units/axes or Kawaii Physics settings.
- No changes to Kawaii Physics 1.11.1 fields.

## Acceptance gates

- The importer loads a real FBX through the pinned dependency on supported Windows Python.
- Scene records preserve mesh geometry, hierarchy, bind matrices, all provided skin influences, UVs, materials and animation metadata.
- No data loss is hidden behind defaults or guessed mappings.
- Focused tests and complete CI matrix pass; skipped real-file tests are reported separately.
- A Windows real-file validation report is required before calling the FBX pipeline production-ready.
