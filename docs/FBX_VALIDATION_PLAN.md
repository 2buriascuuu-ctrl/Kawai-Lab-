# FBX validation plan

## Required fixtures
1. Static mesh with multiple material slots and UVs.
2. Skinned character with branching skeleton and non-uniform weights.
3. Animated character with at least two clips.
4. External-texture and embedded-texture variants.
5. Model with non-identity transforms and known unit scale.

## Measurements
Record FBX version, axis system, handedness, unit scale, node and mesh counts, vertices, polygons, triangles, skeleton roots, bone count, bind-pose matrices, weight sums, influences per vertex, animation names/durations/frame rates/channels, UV channels, normals, materials and texture paths.

## Round trip
Blender source -> KPL import -> KPL export -> Blender reimport -> Unreal 4.27 import.

Compare values and capture evidence. Do not rely on viewport appearance alone for hierarchy, weights or transforms. Reject exports that would silently discard unsupported data.
