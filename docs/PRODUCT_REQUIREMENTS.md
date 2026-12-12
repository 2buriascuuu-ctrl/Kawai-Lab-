# Product requirements baseline

## Purpose
A Windows desktop workbench for preparing and previewing skeletal secondary motion in a Blender-to-Unreal workflow. Target: Unreal Engine 4.27 with Kawaii Physics 1.11.1.

## Core workflow
1. Import a rigged character FBX.
2. Inspect meshes, materials, skeleton hierarchy and skin weights.
3. Import animation FBXs; play, switch clips and scrub frames.
4. Select bone chains for hair, clothing, accessories and supported body parts.
5. Tune global and per-chain plugin parameters.
6. Configure supported sphere, capsule and plane collision constraints.
7. Save, duplicate and apply presets.
8. Export validated assets and a version-specific transfer/configuration package for Unreal.

## Explicit non-goals until validated
- No promise of automatic .uasset or Animation Blueprint generation from the standalone desktop app.
- No claim of exact Kawaii Physics solver parity until compared against the actual UE4.27 plugin.
- No guessed bone names, collision offsets or scale conversions.
- No plugin fields newer than v1.11.1 in the UE4.27 profile.

## Acceptance gates
A. Desktop shell launches and panels are dockable.
B. FBX fixture imports with expected mesh, skeleton, weights, materials, axes and units.
C. Animation playback and frame stepping match the fixture.
D. Skinning and round-trip export validated in Blender and Unreal 4.27.
E. Physics settings match v1.11.1 schema and solver differences are measured frame-by-frame.
F. Windows installer works on a clean machine and a real user project passes.
