# Initial architecture decisions

## Desktop UI: PySide6 (provisional)
Qt provides a dockable main-window model and a documented QOpenGLWidget integration point. The UI remains separate from scene data, FBX adapters and physics.

## FBX adapters: isolate import and export
Do not assume one library is suitable for the entire pipeline. Validate hierarchy, transforms, mesh topology, materials, bind pose, skin weights, animation channels, coordinate axes, units and texture references. Assimp is an import/inspection candidate, not the default final exporter: its FBX exporter source documents caveats involving non-bind-pose skeletal export and blendshape weights.

## Physics: no unverified parity claims
A preview solver must be identified and versioned separately until compared frame-by-frame with UE4.27 plus Kawaii Physics 1.11.1.

## Version boundary
Do not silently include parameter fields from plugin releases newer than 1.11.1.
