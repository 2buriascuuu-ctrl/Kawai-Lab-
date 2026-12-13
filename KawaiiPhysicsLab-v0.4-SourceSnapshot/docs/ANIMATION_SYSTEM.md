# Animation System

## Implemented behavior

- Extract multiple animation clips from FBX.
- Import independent FBX clips when the node tracks match the character rig.
- Linear translation/scale sampling.
- Slerp quaternion interpolation.
- Fixed 30 fps timeline display, scrubbing, stepping, pause and loop.
- Sub-frame time accumulation during playback.
- CPU linear-blend skinning of matching mesh instances.

## Pose precedence

The intended precedence is:

1. Reference/local rig pose.
2. Clip animation pose.
3. Manual bone Euler overrides.
4. Physics preview result.

The current implementation applies animation and manual overrides together before
skinning. A physics-derived final transform is not yet fully propagated to every
skinning bone.

## Known limitations

- No retargeting.
- No root-motion extraction.
- No clip blending or layered animation.
- Missing animation channels remain at their reference transform.
