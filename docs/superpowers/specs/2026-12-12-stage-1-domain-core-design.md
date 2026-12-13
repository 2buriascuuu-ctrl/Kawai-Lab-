# Stage 1 integration design: project data, colliders, and animation core

Date: 2026-12-12
Repository: `2buriascuuu-ctrl/Kawai-Lab-`
Working branch: `integration/audit-043-modules`
Source baseline: user-provided `KawaiiPhysicsLab-v0_4-SourceSnapshot.zip` (v0.4.3)

## Intent

Build the first reusable functional layer of Kawaii Physics Lab by selectively migrating the v0.4.3 project model, collider records, and animation sampling core into the clean repository. This gives later FBX import, viewport, simulation, and Unreal configuration work a stable, testable data contract without replacing the clean repository or its planned HUB interface.

The app is a Windows desktop workbench for a Blender-to-Unreal Engine 4.27 workflow targeting Kawaii Physics 1.11.1. FBX remains the primary interchange format. This stage does not claim to make FBX import/export functional yet.

## Goals

1. Define a namespaced, versioned `.kplab` project representation in the clean package.
2. Preserve and validate project data for characters, animation clip metadata, physics chains/presets, and supported collider records to the extent represented by the v0.4.3 schema.
3. Port sphere, capsule, and plane collider data as pure domain records, with validation and serialization.
4. Port deterministic animation clip sampling: position/scale interpolation, quaternion interpolation, frame sampling, looping, and frame stepping where supported by the source implementation.
5. Keep all migrated domain modules independent of PySide6, pyqtgraph, OpenGL, Assimp, and Unreal Engine.
6. Add tests before implementation and document any intentional schema adapters or behavior differences.
7. Keep all work on this integration branch; do not modify `main`.

## Non-goals

- No FBX importer/exporter or native bridge integration in this stage.
- No GUI, viewport, timeline widgets, skinning, or GPU work.
- No physics solver or claim of Kawaii Physics solver parity.
- No automatic Unreal `.uasset`, Animation Blueprint, or mod generation.
- No migration of the old v0.4.3 GUI or wholesale replacement of the clean repository.
- No new Kawaii Physics fields beyond the verified UE4.27 / v1.11.1 boundary.
- No client or private character assets in the repository.

## Approaches considered

### A. Replace the clean repository with the v0.4.3 snapshot
This would expose more functionality immediately, but would also import the old package structure, tightly coupled UI, unverified dependencies, and stale release assumptions. It conflicts with the clean repo's product requirements and visual direction. Rejected.

### B. Port selected modules directly with minimal adaptation
This preserves the v0.4.3 behavior and reduces initial rewrite effort, but risks leaking old package names and assumptions into the new app. It is acceptable only if each module is isolated behind the new package namespace and compatibility tests.

### C. Port in small domain slices behind explicit clean interfaces
Create new `core/project`, `core/colliders`, and `core/animation` boundaries; adapt source behavior, add focused tests, and preserve old-format compatibility only where the source schema demonstrates it. This takes slightly more setup but keeps UI and file I/O decoupled and makes later FBX and viewport integration safer.

**Selected approach: C.** It follows the migration audit, protects the clean UI foundation, and allows each domain area to be verified independently before the next pipeline layer depends on it.

## Proposed architecture

- `src/kawaii_physics_lab/core/project.py`: versioned project document, serialization/deserialization, schema validation, migrations, and atomic save/load entry points.
- `src/kawaii_physics_lab/core/colliders.py`: typed sphere, capsule, and plane collider records plus validation and JSON-compatible conversion.
- `src/kawaii_physics_lab/core/animation.py`: clip/key data and deterministic sampling/interpolation functions, including quaternion slerp and frame sampling.
- `src/kawaii_physics_lab/core/__init__.py`: intentionally small public exports only; avoid importing UI or optional native libraries.
- `tests/core/test_project.py`, `tests/core/test_colliders.py`, and `tests/core/test_animation.py`: isolated unit and round-trip tests.
- Existing package entry point, PySide6 shell, theme, and CI remain in place. The UI may consume these interfaces in a later stage, but this stage must not add widget dependencies to the core.

Exact class/function names and signatures are implementation decisions to be fixed in the implementation plan after this design is approved. They must be derived from the v0.4.3 source and adapted consistently, not invented from partial summaries.

## Data and compatibility rules

- Keep project files versioned and validate unsupported or malformed versions with actionable errors.
- Save atomically so an interrupted write does not corrupt the previous project file.
- Round-trip supported project fields without silently dropping them.
- Keep collider shape and dimensional values explicit; reject invalid dimensions and non-finite values.
- Keep animation time/frame conventions explicit and deterministic. Preserve quaternion interpolation semantics from the source implementation.
- Do not guess coordinate axes, unit conversions, skeleton names, or bone mappings. Those belong to the FBX/scene integration stage and must be driven by inspected source data or fixtures.
- If the old schema needs adaptation, write a migration/adapter and tests rather than allowing legacy field names to spread through the new package.
- Keep Kawaii Physics 1.11.1 plugin configuration separate from generic project and animation data.

## Testing and acceptance

The stage is accepted only when all of the following are demonstrated:

1. Project serialization/deserialization round-trips representative project data.
2. Supported schema migration tests prove old supported project versions migrate to the current version; unknown future versions fail clearly rather than being guessed.
3. Atomic-save tests prove a failed write does not replace a valid existing project.
4. Sphere, capsule, and plane collider records serialize and deserialize; invalid and non-finite dimensions are rejected.
5. Animation tests cover keyframe boundary behavior, interpolation, quaternion slerp, clip duration, loop boundaries, and frame stepping.
6. Core tests run without importing PySide6, pyqtgraph, OpenGL, Assimp, or Unreal modules.
7. The existing clean-repo CI remains green on its supported Windows and Ubuntu Python matrix.
8. Test evidence is reported precisely; skipped tests are not counted as passing validation.

## Risks and mitigations

- **Legacy schema coupling:** inspect and adapt source records; test serialization at the boundary.
- **Time/frame ambiguity:** document source convention and pin it with boundary tests before UI integration.
- **Numerical edge cases:** test zero-length quaternions, duplicate timestamps, empty clips, and non-finite values; preserve source behavior only where it is valid and deterministic.
- **Scope creep into FBX or GUI:** defer those layers until these domain contracts are stable.
- **False confidence from scaffold CI:** add the new tests to CI and report the exact test matrix and any skips.

## Decisions left to the implementer

- Exact public API names and immutable/mutable data choices, provided they preserve source semantics and remain easy for the UI to consume.
- The smallest safe schema migration mechanism compatible with the v0.4.3 format.
- Whether a small shared validation helper is justified; avoid a general framework.
- The exact numerical tolerances for interpolation tests, chosen from the source's numeric representation and made explicit in tests.

## Builder review

No independent subagent is available in this session. I reviewed this document as the downstream implementer. The project purpose, target plugin version, migration approach, domain boundaries, non-goals, and acceptance gates are explicit enough to plan without asking the user to repeat prior decisions. The open details above are implementation choices and do not change the requested product behavior.
