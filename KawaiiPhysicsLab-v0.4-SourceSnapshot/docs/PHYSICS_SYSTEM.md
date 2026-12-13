# Physics System

## Implemented

- Versioned Kawaii Physics parameter export.
- Global project and per-group parameter data.
- Fixed-timestep local preview state (`1/60 s` default).
- Deterministic reset, cache accumulator and state digest support.
- Spherical, capsule and planar collider project records.
- World-collision and self-collision export flags.
- Explicit gravity vector and wind property mapping in supported profiles.

## Required interpretation

The local `FixedTimestepPreview` is a generic chain simulator for authoring
trends and checking collisions. It is not a copy or validated reproduction of
Kawaii Physics. Parameters use Unreal-style vector units where possible, but
motion parity is not claimed.

## Planned missing pipeline

- Drive final transforms from the animated reference pose.
- Apply physics to real hierarchy chains instead of an isolated test chain.
- Surface per-bone curve evaluation and inheritance in the Details panel.
- Add warm-up behavior according to plugin-version support.
- Validate exact plugin behavior against UE4.27/Kawaii Physics 1.11.1.
