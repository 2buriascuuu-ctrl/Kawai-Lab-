# Kawaii Physics Lab — Architecture

## Source model

The Windows application is reconstructed from the validated v0.3 source archive.
`apply_v04_overlay.py` and `apply_v04_unreal.py` patch that source into the
v0.4 implementation. Overlay modules are the maintained source for new editor
features.

## Main layers

- `editor_shell.py`: persistent Qt HUB, balanced docks, top-level menus and
  bottom-only timeline.
- `viewer.py`: PyQtGraph/OpenGL shaded mesh, skeleton and camera viewport.
- `importer.py`: Assimp/trimesh FBX and generic model import/reporting.
- `skin_loader.py` / `skinning.py`: CPU linear-blend skinning.
- `animation.py`: clip extraction and deterministic key sampling.
- `physics_preview.py`: fixed-timestep local preview solver.
- `colliders.py`: backward-compatible collider project records.
- `unreal_export/`: versioned Unreal property serialization and package generation.
- `project.py` in the reconstructed app: `.kplab` project migration and storage.

## Data flow

`FBX/GLB -> scene + hierarchy -> viewport`

`Clip keys -> local pose -> global transforms -> CPU LBS -> viewport`

`Project groups + physics defaults -> preview/cache -> viewport`

`Project groups/colliders -> version profile -> JSON/report/editor script`

The viewport uses a registered PyQtGraph shader (`shaded`) for triangle
surfaces. Geometry without material/texture data is still drawn with a neutral
fallback color. External diffuse texture sampling remains a per-vertex preview;
it is not full-resolution GPU material rendering.

An MHUR character/tuning catalog synchronizer is not implemented. Future catalog
providers must use a documented public data source or user-supplied,
already-exported structured files. The app does not collect, store or use game
decryption keys.

## Thread and UI boundaries

Qt widgets remain in the GUI thread. Import/export and native bridge operations
are invoked from application actions and report errors through Qt dialogs.
Long-running operations must not be implemented in a background thread that
accesses Qt widgets directly.
