# Kawaii Physics Lab

Clean-start Windows desktop editor for the Blender to FBX to Unreal Engine 4.27 workflow, targeting Kawaii Physics 1.11.1 (20230830-v1.11.1).

> **Status: foundation scaffold.** The HUB shell is an interface prototype. FBX import/export, skeletal skinning, animation playback, physics simulation and Unreal asset automation are not implemented yet.

## Initial stack candidate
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
