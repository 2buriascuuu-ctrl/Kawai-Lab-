# Migration audit: v0.4.3 source snapshot -> clean KPL repository

Date: 2026-12-12
Target repository: `2buriascuuu-ctrl/Kawai-Lab-`
Audit branch: `integration/audit-043-modules`
Source: user-provided `KawaiiPhysicsLab-v0_4-SourceSnapshot.zip` (VERSION 0.4.3)

## Executive decision

Do not replace the clean-start repository with the 0.4.3 snapshot and do not copy its GUI wholesale.
Use 0.4.3 as a source of reusable domain/pipeline modules. Keep the new repository's package name,
entry point, CI, product requirements, and visual direction. Port in small, reviewable slices with
compatibility tests and real FBX fixtures.

The new repository is still an honest UI foundation: its README explicitly says FBX import/export,
skinning, animation playback, physics simulation, and Unreal automation are not implemented.
The 0.4.3 archive contains substantial implementations for those areas, but it is not a verified
production release.

## Inventory and evidence

The 0.4.3 snapshot contains 80 archive entries and approximately 7,493 lines across its Python
application modules and tests. Its modules include:

- `importer.py`: Assimp FBX import, geometry, hierarchy, UV/material records and import reporting.
- `skin_loader.py` + `skinning.py`: bone/weight loading and CPU linear-blend skinning.
- `animation.py`: clip extraction, interpolation, quaternion slerp and frame sampling.
- `project.py`: versioned `.kplab` project data, migrations and atomic saves.
- `physics.py` + `physics_preview.py`: generic local preview simulation.
- `colliders.py`: sphere/capsule/planar collider records.
- `unreal_export/`: versioned Kawaii Physics profiles, payload generation and reports.
- `fbx_native.py` + `native/fbx_bridge/`: native FBX export helper and structural verification.
- `viewer.py`, `editor_shell.py`, `app.py`: PyQtGraph/OpenGL viewport and Qt editor UI.

The old GUI is heavily coupled: `app.py` is 1,244 lines and `editor_shell.py` is 1,639 lines.
Those files should be mined for behavior, not transplanted as the new architecture.

## Dependency and integration risks

The snapshot's `requirements.txt` declares:
- PySide6-Essentials >=6.7,<7
- pyqtgraph >=0.13.7
- PyOpenGL >=3.1.7
- trimesh >=4.4
- Pillow >=10,<13
- numpy >=1.26
- assimp_py ==1.2.0
- pytest >=8.0
- pyinstaller >=6.10

The clean repo currently declares the PySide6 meta-package >=6.7,<7 and only adds test tools
as development dependencies. Do not blindly combine PySide6 and PySide6-Essentials pins:
choose one consistent Qt installation strategy after a Windows packaging spike.

Other risks:
1. `assimp_py` is pinned to 1.2.0 in the old snapshot. Its wrapper API must be tested against that
   exact wheel on Windows; native Assimp documentation is not a substitute for wrapper documentation.
2. The FBX native bridge is source code, not a ready-to-use binary in this source snapshot.
   Its CMake build fetches Assimp v6.0.6 and compiles an FBX-only helper. The packaged app must
   build, locate, ship and verify that executable on Windows.
3. PyQtGraph's 3D system requires PyOpenGL and its own documentation describes the 3D scenegraph
   as early in development. Treat it as a viewport prototype until GPU/driver tests pass on Windows.
4. The preview's external diffuse texture path bakes sampled texture colors into vertex colors;
   it is not a PBR material renderer. Embedded FBX texture handling is documented as unreliable.
5. Assimp FBX export has format limitations. In particular, the Assimp exporter source documents
   incomplete blendshape/morph-weight export. Do not promise preservation of every FBX feature.
6. The archive includes Kawaii Physics 1.22.0 profile data as an alternative. The product's primary
   target remains UE4.27 + Kawaii Physics 1.11.1; keep 1.22 hidden/secondary until separately required.
7. The local physics preview is explicitly generic, not a replica of Kawaii Physics. It must never be
   presented as plugin-parity simulation.

## Verified test evidence and gaps

A previous isolated run against selected v0.4.3 modules reported 34 passed and 3 skipped:
`tests/test_core.py`, `test_unreal_export.py`, `test_skinning.py`, and `test_animation.py`.
That was not a full-suite run. GUI and real FBX bridge/round-trip tests were not established in that
environment because PySide6, pyqtgraph, OpenGL and assimp_py were unavailable. Some tests require
a real FBX fixture and/or the native bridge and skip when those are not configured.

The clean repo's existing green CI only validates its current scaffold smoke tests. It does not
validate the old source modules or a real FBX import/export round trip.

## Recommended migration boundaries

| Slice | Source modules | Destination boundary | Acceptance gate |
|---|---|---|---|
| 1. Domain/project schema | `project.py`, `colliders.py` | `core/project`, `core/colliders` | Round-trip, schema migration, atomic save tests |
| 2. Animation data | `animation.py` | `core/animation` | Deterministic interpolation, quaternion, frame sampling tests |
| 3. Physics preview | `physics.py`, `physics_preview.py` | `simulation/preview` | Deterministic fixed-step tests; UI labels it approximate |
| 4. FBX import | `importer.py`, `skin_loader.py` | `io/fbx` | Windows wheel test + representative FBX fixture; hierarchy, weights, axes and units checked |
| 5. Skinning | `skinning.py` | `viewport/skinning` or `core/skinning` | Known-pose comparison against Blender |
| 6. Unreal config | `unreal_export/` and only the 1.11 profile | `io/unreal/kawaii_1_11` | Profile field audit against supplied 1.11.1 plugin source; JSON/report tests |
| 7. FBX export | `fbx_native.py`, native bridge | `io/fbx/export` | Windows native build + import/export round-trip fixture in Blender and UE |
| 8. UI behavior | selected patterns from `editor_shell.py` | new PySide6 views/controllers | No monolithic transplant; user workflow smoke tests |

Port pure data/algorithm modules before GUI code. Keep Qt widgets out of domain and file-format modules.
Use adapters around old schemas instead of letting the old package name leak into the new app.

## FBX-specific decision

Do not change the primary interchange format away from FBX based on the current evidence.
The old importer is an Assimp-based FBX path and the native bridge is intended for modified FBX export.
However, import success is not export success: validate both directions independently with a known,
non-private test character from Blender. Preserve source FBX and write exports to a new path.

Before calling export "working", verify:
- mesh count, vertex/index count, normals and UV channels;
- skeleton hierarchy, parent relationships and bind/offset matrices;
- bone names and weight assignments;
- animation stacks, tracks and key counts;
- coordinate system, unit scale and transforms;
- file opens in Blender and Unreal 4.27 without repair;
- no silent loss of unsupported data (especially morph targets/material features).

## Immediate implementation order

1. Add isolated tests for project schema and animation core in the clean repo.
2. Port project/collider/animation modules with namespaced imports and no GUI dependencies.
3. Add importer behind an adapter and make missing native dependencies produce actionable diagnostics.
4. Add an FBX fixture test job on Windows; never silently count a skipped fixture test as validation.
5. Integrate the viewport only after the import model contract is stable.
6. Port the UE4.27/Kawaii Physics 1.11.1 exporter with explicit unsupported-field reporting.
7. Build and test the native FBX bridge on Windows before enabling the Export FBX action.
8. Only then merge the integration branch into main.

## Decisions intentionally not made yet

- No dependency pins have been changed in the clean repo.
- No v0.4.3 application files have been copied into `src/`.
- No claims of working Windows GPU viewport, full FBX fidelity, or Unreal runtime parity are made.
- No user/client character assets are to be committed. Use a small redistributable fixture or a fixture
  supplied by the user specifically for testing.
