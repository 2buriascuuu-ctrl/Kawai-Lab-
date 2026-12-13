# Kawaii Physics Lab

Clean-start Windows desktop editor for the Blender to FBX to Unreal Engine 4.27 workflow, targeting Kawaii Physics 1.11.1 (20230830-v1.11.1).

> **Status: staged development.** The UI remains a foundation prototype. Stage 1 adds the UI-independent project, collider, and animation domain core. FBX file import/export, skeletal skinning, the 3D viewport, physics simulation, and Unreal asset automation remain unimplemented.

## Domain core (Stage 1)\n- Versioned `.kplab` project schema 5 with legacy-field migration and atomic persistence.\n- Validated spherical, capsule, and planar collider records.\n- Animation clip/key records, conservative bone-name aliases, pose sampling, and explicit-FPS timeline helpers.\n- See [Domain Core documentation](docs/DOMAIN_CORE.md) for supported contracts and exclusions.\n\n## Initial stack candidate
- Python 3.10+
- PySide6 desktop UI
- Qt dock widgets for Outliner, Details and Timeline
- A separately implemented 3D viewport and FBX pipeline

## Development gates
1. Desktop foundation and automated smoke tests.
2. FBX import spike: mesh, skeleton, weights, materials, axes and units.
3. Animation import, playback and frame scrubbing.
4. Skinning viewport verified against Blender.
5. Physics parameters mapped to the exact Kawaii Physics 1.11.1 source and solver validated against UE4.27.
6. FBX round-trip verified in Blender and Unreal.
7. Windows packaging and real-project acceptance test.

A visible UI control is not evidence that its feature is implemented. Each gate requires test evidence. Do not claim exact solver parity until measured against the target plugin.

## Target compatibility
- Unreal Engine 4.27.x
- Kawaii Physics 1.11.1
- Primary interchange: FBX

## Privacy
Do not commit private character models, client commission assets, or proprietary game assets to a public repository.


## FBX scene import

See [FBX import pipeline](docs/FBX_IMPORT.md) and the [CI validation report](docs/FBX_IMPORT_VALIDATION_REPORT.md) for Python 3.12+ setup, supported Assimp data, import API, validation procedure and current limitations. Import is implemented in `kawaii_physics_lab.io.import_fbx`; FBX export and Unreal asset generation are not part of this stage.
