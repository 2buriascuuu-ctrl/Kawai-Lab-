# Domain Core — Stage 1

The `kawaii_physics_lab.core` package provides UI-independent project persistence, collider records, and deterministic animation data/sampling.

## Project documents

- Current schema: **5** (`SCHEMA_VERSION`).
- Supported v1/v2 compatibility aliases include `radius` → `collision_radius` and `reset_bone_transform_when_bone_lost` → `reset_bone_transform_when_bone_not_found`.
- Documents with a schema newer than 5 are rejected instead of silently rewritten.
- `.kplab` persistence uses UTF-8 JSON and a same-directory temporary file followed by atomic replacement. Optional timestamped backups retain the 20 newest copies.
- Supported project state includes model and animation paths, groups, bone rotations, colliders, presets, global physics, simulation configuration, layout state, viewport state, and notes.

## Colliders

`Collider` supports exactly `spherical`, `capsule`, and `planar`. Offsets are three-component finite vectors; radius and length are finite, non-negative scalar values. Their physical units and mapping to Unreal's Kawaii Physics component still require validation against the target UE4.27 plugin.

## Animation

- Clip sampling accepts time in **seconds** and converts to the clip's `ticks_per_second` internally.
- Position and scale are linearly interpolated; rotations use shortest-path quaternion slerp.
- Sampling clamps to the clip duration. Duplicate key timestamps are allowed; sampling exactly at a duplicate timestamp selects the last duplicate key.
- Timeline helpers require an explicit caller-supplied FPS; FPS is not inferred from FBX by these helpers.
- Bone aliases use exact or uniquely normalized names only. This is conservative name matching, not semantic retargeting.
- Assimp-like in-memory animation objects can be adapted without importing Assimp. File-based FBX loading is deferred to the FBX integration stage.

## Stage 1 exclusions

This stage does **not** implement FBX file import/export, the 3D viewport, skinning, a Kawaii Physics solver replica, Unreal asset generation, or in-engine application/validation of exported settings. It establishes the domain layer those later systems can consume.
