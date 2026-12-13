# FBX Scene Import Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Import real FBX scenes into validated KPL scene records without losing node hierarchy, mesh channels, skin weights, bind matrices or animation metadata.

**Architecture:** Use the pinned `assimp-py==1.2.0` adapter behind a lazy-loading I/O boundary and translate Assimp memoryviews into owned NumPy arrays and dependency-free scene records. Preserve source transforms and sparse per-bone weights; reject malformed or ambiguous data instead of guessing.

**Tech Stack:** Python 3.12+, NumPy, assimp-py 1.2.0 / Assimp 6.0.5, pytest, GitHub Actions.

**Spec:** docs/superpowers/specs/2026-12-12-fbx-scene-import-design.md

## Global Constraints
- Target workflow remains Windows + Blender + Unreal Engine 4.27 + Kawaii Physics 1.11.1.
- FBX remains the primary interchange format.
- Supported runtime is Python >=3.12 because the required skeletal data API is in assimp-py 1.2.0.
- Do not use Process_LimitBoneWeights or otherwise silently truncate source influences.
- Preserve mesh-local vertices and node transforms; do not pre-transform, change axes, flip UVs or infer units.
- No PySide6, OpenGL or Unreal imports in the scene data package.
- This stage is import-only; no FBX exporter or claim of lossless round-trip.

## Review Focus
- Assimp memoryviews must be copied before scene lifetime ends; test that returned arrays own their memory.
- Duplicate node names must not cause guessed bone binding; test ambiguous bone names.
- Zero ticks-per-second must not cause division by zero or invented FPS; test duration normalization.
- Missing normals, UVs, colors, textures or animation tracks must remain optional, not fabricated.
- Non-finite values, invalid face indices, negative weights and weights referencing nonexistent vertices must fail clearly.

---

### Task 1: Pin the importer runtime and CI matrix

**Files**
- Modify: pyproject.toml
- Modify: .github/workflows/tests.yml
- Test: tests/io/test_dependency_contract.py

**Interfaces**
- Runtime requires Python >=3.12 and exact `assimp-py==1.2.0`.
- CI matrix becomes Windows/Ubuntu × Python 3.12/3.13.

- [ ] Write tests asserting the declared Python floor and exact assimp-py dependency.
- [ ] Run focused tests and confirm they fail against the current project metadata.
- [ ] Update project metadata and CI to install the importer dependency on all four matrix jobs.
- [ ] Run focused tests and the full suite; verify package resolution on supported versions.
- [ ] Commit: `pin assimp skeletal importer runtime`.

### Task 2: Define validated dependency-free scene records

**Files**
- Create: src/kawaii_physics_lab/scene/__init__.py
- Create: src/kawaii_physics_lab/scene/data.py
- Create: tests/scene/test_scene_data.py

**Interfaces**
- `NodeData(name, transform, mesh_indices, children)`
- `BoneData(name, node_name, armature_name, offset_matrix, vertex_ids, weights)`
- `MeshData(name, vertices, faces, material_index, normals=None, tangents=None, bitangents=None, texcoords=(), colors=(), bones=())`
- `MaterialData(name, properties, texture_refs)`
- `ImportedScene(source_path, root_node, meshes, materials, animations, importer_name, importer_version, warnings=())`
- Every numeric array is an owned, C-contiguous NumPy array with documented dtype and finite-value validation.

- [ ] Write tests for shape, dtype, ownership, finite-value validation, face-index bounds, nonnegative weights, vertex-index bounds and node mesh-index bounds.
- [ ] Run focused tests and confirm expected failures.
- [ ] Implement frozen records that copy source buffers and mark stored arrays read-only.
- [ ] Verify tests and commit: `add validated imported scene records`.

### Task 3: Implement Assimp FBX scene importer

**Files**
- Create: src/kawaii_physics_lab/io/__init__.py
- Create: src/kawaii_physics_lab/io/fbx_importer.py
- Create: tests/io/test_fbx_importer.py

**Interfaces**
- `FBXImportError(RuntimeError)`
- `import_fbx(path: str | Path) -> ImportedScene`
- Lazy-load `assimp_py`; call `import_file` with `Process_Triangulate | Process_ValidateDataStructure | Process_PopulateArmatureData`.
- Never enable `Process_LimitBoneWeights`, `Process_PreTransformVertices`, `Process_FlipUVs`, or `Process_MakeLeftHanded` by default.
- Recursively preserve root-node hierarchy, local 4x4 transforms and mesh indices.
- Copy vertices, faces, normals, tangents, bitangents, all available UV/color channels, material indices, texture references, bone offset matrices and sparse per-bone vertex weights.
- Keep all source influences; do not silently normalize or truncate stored weights.
- Resolve bone nodes by Assimp-provided node_name when available; fallback to exact unique node-name match only. Record unresolved/ambiguous bindings as explicit warnings and never select an arbitrary duplicate.
- Reject missing files, unsupported extension, failed/empty scenes and malformed numeric data with actionable errors.

- [ ] Write duck-typed fake Assimp fixtures for static and skinned scenes; assert importer calls expected flags and preserves data.
- [ ] Add tests for multiple meshes/materials, branching nodes, non-identity transforms, missing optional channels, invalid indices, negative/non-finite weights, ambiguous bone names and unreadable files.
- [ ] Run focused tests and confirm expected failures.
- [ ] Implement importer adapter and convert memoryviews into owned NumPy arrays.
- [ ] Run focused tests and full suite; commit: `import FBX meshes skeletons and skin weights`.

### Task 4: Adapt Assimp animation channels

**Files**
- Modify: src/kawaii_physics_lab/core/animation.py only if a compatibility defect is demonstrated by a test.
- Modify: src/kawaii_physics_lab/io/fbx_importer.py
- Test: tests/io/test_fbx_animation_import.py

**Interfaces**
- ImportedScene.animations contains existing `AnimationClip` records.
- Map Assimp 1.2.0 position/rotation/scaling key memoryviews through `AnimationClip.from_assimp`.
- Preserve animation names, source duration and ticks-per-second metadata. If ticks-per-second is zero, use the Stage 1 explicit fallback policy and document that source timing was unspecified; do not label the fallback as actual FBX FPS.

- [ ] Write tests for multiple clips, position/rotation/scaling keys, empty animation arrays, zero tick rate and source path.
- [ ] Run focused tests and confirm expected failures.
- [ ] Implement explicit Assimp-to-core adapter without importing Assimp in core.
- [ ] Run focused tests and full suite; commit: `import FBX animation channels`.

### Task 5: Add real-file integration gate and user validation guide

**Files**
- Create: tests/integration/test_real_fbx_import.py
- Create: docs/FBX_IMPORT.md
- Modify: README.md
- Modify: .github/workflows/tests.yml

**Interfaces**
- Optional real-file test reads `KPL_TEST_FBX`; skip with a clear reason if not supplied.
- Document Windows validation with one small Blender FBX and the user's Tsuyu FBX; record geometry, node, mesh, material, UV, bone, weight and animation counts.
- CI must always run synthetic adapter tests; real-file test is separately reported as skipped when no fixture is available.

- [ ] Write opt-in integration test and prove it skips cleanly without KPL_TEST_FBX.
- [ ] Document exact install, import API, diagnostics, supported data and known limits.
- [ ] Run `pytest -q`, `ruff check .`, and fresh import-isolation check.
- [ ] Confirm all four CI matrix jobs complete successfully.
- [ ] Commit: `document and verify FBX import pipeline`.

## Completion report requirements

Report branch and exact commit, exact test/lint outputs, CI results for Windows/Ubuntu Python 3.12/3.13, and whether a real FBX fixture was actually tested. Never describe synthetic tests as proof of real-file compatibility. State that FBX export, viewport rendering, skinning display, physics solver and Unreal application remain later stages.
