# Stage 1 Domain Core Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Integrate a tested, UI-independent project document, collider model, and deterministic animation sampling core into the clean Kawaii Physics Lab package.

**Architecture:** Port verified v0.4.3 domain behavior into src/kawaii_physics_lab/core/ using the new package namespace, explicit validation, and compatibility adapters. Keep persistence, collider records, and animation math independent from the desktop UI and optional FBX/native dependencies.

**Tech Stack:** Python 3.10+, dataclasses, pathlib, json, NumPy, pytest.

**Spec:** docs/superpowers/specs/2026-12-12-stage-1-domain-core-design.md

## Global Constraints
- Target workflow remains Windows + Blender + Unreal Engine 4.27 + Kawaii Physics 1.11.1.
- FBX remains the primary interchange format; this stage does not implement FBX import/export.
- Core modules must not import PySide6, pyqtgraph, OpenGL, Assimp, or Unreal modules.
- Keep all changes on integration/audit-043-modules; do not modify main.
- Do not claim solver parity or automatic Unreal asset generation.
- Preserve supported v0.4.3 project fields and schema version 5 migration behavior; reject future schema versions.
- Do not add Kawaii Physics properties beyond the verified 1.11.1 boundary.

## Review Focus
- Malformed or future-version project documents must fail with actionable errors instead of being silently rewritten.
- Interrupted project writes must preserve the previous valid file.
- Collider vectors with wrong dimensions, negative dimensions, NaN, or infinity must be rejected.
- Duplicate animation timestamps, empty key series, zero/invalid quaternions, and non-finite clip times need deterministic tested behavior.
- Animation tracks referring to missing or duplicate skeleton node names must fail explicitly rather than silently map to another bone.

---

### Task 1: Establish the isolated core package

**Files**
- Create: src/kawaii_physics_lab/core/__init__.py
- Create: tests/core/__init__.py
- Test: tests/core/test_core_imports.py

**Interfaces**
- Produces package kawaii_physics_lab.core; importing it must not load optional UI, graphics, FBX, or Unreal dependencies.

- [ ] Write test test_core_package_imports_without_optional_runtime_modules. Import kawaii_physics_lab.core and assert PySide6, pyqtgraph, OpenGL, assimp_py, and Unreal modules are not loaded into sys.modules.
- [ ] Run pytest tests/core/test_core_imports.py -q; expected FAIL because the package does not exist.
- [ ] Create a minimal core/__init__.py with a module docstring and empty __all__; do not eagerly import domain modules.
- [ ] Run the focused test; expected PASS.
- [ ] Commit: git add src/kawaii_physics_lab/core tests/core && git commit -m "add isolated domain core package".

### Task 2: Port versioned project documents and safe persistence

**Files**
- Create: src/kawaii_physics_lab/core/project.py
- Test: tests/core/test_project.py
- Reference: v0.4.3 kawaii_lab/project.py, tests/test_v04_project.py, tests/test_core.py

**Interfaces**
- SCHEMA_VERSION = 5; default_params() -> dict; default_curves() -> dict; PhysicsGroup; Project.
- Project.to_dict() -> dict; Project.from_dict(data: dict) -> Project; Project.save(path, backup_dir=None) -> Path; Project.load(path) -> Project.
- Preserve supported fields: identity/timestamps, model path, groups, bone rotations, animation paths, colliders, presets, global physics, simulation config, layout state, viewport state, notes.

- [ ] Write test_project_roundtrip_preserves_all_supported_fields: include a group, bone rotation, animation path, all three collider dictionaries, preset, global physics, simulation config, layout and viewport state; save/load and compare every field.
- [ ] Write test_legacy_v1_and_v2_group_fields_migrate_to_schema_5: cover radius -> collision_radius, reset_bone_transform_when_bone_lost -> reset_bone_transform_when_bone_not_found, and default override_keys.
- [ ] Write test_future_project_schema_is_rejected: version 6 raises ValueError with an actionable message.
- [ ] Write test_non_object_project_document_is_rejected: list, string, and null roots raise a clear ValueError.
- [ ] Write test_atomic_save_failure_preserves_existing_project: simulate failure during replacement/write; assert prior bytes remain unchanged and temporary files are cleaned.
- [ ] Write test_backup_retention_keeps_latest_twenty: backup mode preserves the newest 20.
- [ ] Run pytest tests/core/test_project.py -q; expected FAIL before implementation.
- [ ] Implement v0.4.3 PhysicsGroup and Project dataclasses/default factories, schema 5, supported alias migrations, and missing optional-field defaults. Reject non-dict root data and future schema versions.
- [ ] Implement UTF-8 JSON persistence: create parent directories, write/fsync a temporary file in the destination directory, atomically replace, optionally create timestamped backups and retain at most 20. On failure remove the temporary file and preserve the old destination.
- [ ] Run focused project tests; expected PASS.
- [ ] Commit: git add src/kawaii_physics_lab/core/project.py tests/core/test_project.py && git commit -m "add versioned project persistence".

### Task 3: Add validated sphere, capsule, and plane collider records

**Files**
- Create: src/kawaii_physics_lab/core/colliders.py
- Test: tests/core/test_colliders.py
- Reference: v0.4.3 kawaii_lab/colliders.py

**Interfaces**
- Collider fields: name, kind="spherical", enabled=True, driving_bone="", offset_location, offset_rotation, radius=5.0, length=10.0, limit_type="Outer".
- to_dict() -> dict; from_dict(data: dict) -> Collider.
- Accepted kinds exactly spherical, capsule, planar. Preserve v0.4.3 serialized field names.

- [ ] Write test_each_supported_collider_kind_roundtrips for spherical, capsule and planar records.
- [ ] Write test_collider_defaults_match_v043: radius 5, length 10, enabled true, Outer limit.
- [ ] Write test_unknown_collider_kind_is_rejected.
- [ ] Write test_collider_vectors_require_three_finite_components: reject wrong-length, NaN and infinite offsets.
- [ ] Write test_negative_collider_dimensions_are_rejected: reject negative radius/length; zero remains valid.
- [ ] Run pytest tests/core/test_colliders.py -q; expected FAIL before implementation.
- [ ] Implement the v0.4.3 record contract with immutable three-component tuples internally and JSON lists in to_dict(). Validate in __post_init__ and from_dict so direct construction cannot bypass validation.
- [ ] Run focused collider tests; expected PASS.
- [ ] Commit: git add src/kawaii_physics_lab/core/colliders.py tests/core/test_colliders.py && git commit -m "add validated collider domain records".

### Task 4: Port deterministic animation clip data and pose sampling

**Files**
- Create: src/kawaii_physics_lab/core/animation.py
- Test: tests/core/test_animation.py
- Reference: v0.4.3 kawaii_lab/animation.py and tests/test_animation.py

**Interfaces**
- Immutable KeySeries(times, values), AnimationTrack(node_name, positions, rotations, scales), AnimationClip(name, duration, ticks_per_second, tracks, source_path="").
- Each record provides from_dict()/to_dict(); KeySeries.from_assimp(channel, component, width), AnimationTrack.from_assimp(channel), and AnimationClip.from_assimp(animation, source_path="") accept Assimp-like objects by duck typing without importing Assimp. AnimationClip.duration_seconds -> float.
- Pure functions: extract_animation_clips(animations, source_path=""), build_bone_alias_map(source_track_names, target_names) -> dict, retarget_clip_to_rig(clip, target_names) -> tuple[AnimationClip, list[str]], sample_clip_local_transforms(clip, nodes, seconds) -> dict[str, numpy.ndarray].
- Sampling accepts seconds, converts to ticks internally, clamps to clip duration, linearly interpolates position/scale, and uses shortest-path quaternion slerp.
- No Assimp import at module import time. Assimp-specific file loading is deferred to the FBX integration stage.

- [ ] Write test_key_series_roundtrip_and_rejects_invalid_dimensions_or_nonfinite_values.
- [ ] Write test_duplicate_key_times_are_deterministic_and_zero_quaternions_are_handled_safely: duplicate timestamps follow the source's right-side search behavior; zero-length quaternion inputs produce finite normalized output or a clear validation error, never NaN.
- [ ] Write test_clip_roundtrip_preserves_tracks_and_source_metadata.
- [ ] Write test_sampling_interpolates_translation_and_scale.
- [ ] Write test_sampling_uses_shortest_path_quaternion_slerp.
- [ ] Write test_sampling_clamps_before_first_and_after_last_key.
- [ ] Write test_sampling_preserves_unanimated_transform_components.
- [ ] Write test_sampling_rejects_duplicate_node_names_missing_tracks_and_nonfinite_time.
- [ ] Write test_alias_mapping_only_accepts_unique_normalized_names.
- [ ] Write test_empty_or_invalid_clips_are_rejected, including non-finite/zero duration, non-positive tick rate, and empty track collection.
- [ ] Write test_frame_time_loop_and_step_boundaries_are_deterministic: explicit FPS, frame-to-seconds conversion, clamping without loop, wrapping with loop, signed one-frame stepping.
- [ ] Run pytest tests/core/test_animation.py -q; expected FAIL before implementation.
- [ ] Implement immutable records and JSON conversion from the v0.4.3 behavior. Preserve the 25 ticks/second fallback only for source animation objects; serialized clips require finite positive duration and tick rate.
- [ ] Implement conservative exact/unique-normalized bone aliasing, matrix decomposition/recomposition, and shortest-path slerp. Raise clear errors for duplicate skeleton names and missing track nodes.
- [ ] Implement frame_to_seconds(frame: int, frames_per_second: float) -> float; seconds_to_frame(seconds: float, frames_per_second: float) -> int; normalize_clip_time(seconds: float, duration: float, loop: bool) -> float; step_frame(frame: int, delta: int, frame_count: int, loop: bool) -> int. Use round-half-up for seconds-to-frame; clamp non-looping values and wrap looping values over valid frame range. Document that FPS is supplied by the caller, not inferred from FBX.
- [ ] Run focused animation tests; expected PASS.
- [ ] Commit: git add src/kawaii_physics_lab/core/animation.py tests/core/test_animation.py && git commit -m "add deterministic animation sampling core".

### Task 5: Wire core tests into CI and document the domain boundary

**Files**
- Modify: pyproject.toml only if test discovery/configuration requires it.
- Modify: README.md
- Create: docs/DOMAIN_CORE.md
- Test: all tests/core/test_*.py

**Interfaces**
- One documented import surface for project, collider and animation domain types; CI runs core tests on existing Windows/Ubuntu Python 3.11/3.12 matrix.

- [ ] Inspect current CI/test discovery; change configuration only if tests/core is not already discovered.
- [ ] Document schema 5/migrations, collider kind and units caveat, animation seconds/ticks convention, caller-supplied FPS, and explicit absence of FBX loading, UI, solver parity and Unreal asset generation.
- [ ] Run pytest -q; expected all existing and new tests PASS; report skips separately.
- [ ] Run ruff check .; expected no lint errors.
- [ ] Run a fresh-process import-isolation check: python -c "import sys; import kawaii_physics_lab.core; forbidden={'PySide6','pyqtgraph','OpenGL','assimp_py'}; assert not any(name.split('.')[0] in forbidden for name in sys.modules)" ; expected exit 0.
- [ ] Commit: git add README.md docs/DOMAIN_CORE.md pyproject.toml tests/core && git commit -m "document and verify domain core integration".

## Completion report requirements
Report exact commit SHA and branch, exact test command and pass/fail/skip counts, lint result, and whether CI completed on all four OS/Python combinations. Explicitly state that this stage does not validate real FBX import/export, the 3D viewport, physics solver, or in-engine Unreal application of settings.
