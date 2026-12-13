# FBX import integration validation report

Date: 2026-12-12/13
Branch: `feature/fbx-scene-import`
Pull request: https://github.com/2buriascuuu-ctrl/Kawai-Lab-/pull/2
Validated head: `4e470ab62579745209c7ccef9b14f7c8fbcc8955`

## Automated CI

GitHub Actions run: https://github.com/2buriascuuu-ctrl/Kawai-Lab-/actions/runs/49047889286

| Runner | Python | Result |
|---|---:|---|
| Ubuntu | 3.12 | PASS — 47 passed, 1 skipped |
| Ubuntu | 3.13 | PASS — 47 passed, 1 skipped |
| Windows | 3.12 | PASS — 47 passed, 1 skipped |
| Windows | 3.13 | PASS — 47 passed, 1 skipped |

The new FBX import module lint check passed in all four jobs. The real-file integration test was skipped because `KPL_TEST_FBX` was not supplied.

## Issues found and fixed during CI

- Existing core animation tests exposed a missing zero-length quaternion validation in the generic key-series constructor. Added the invariant.
- Existing duplicate-node and unknown-collider validation messages had capitalization inconsistent with their tests. Normalized the messages.
- Core import-isolation test was order-dependent because the FBX adapter test imports Assimp first. Reworked it to run in a fresh Python subprocess.
- Repository-wide Ruff check exposed unrelated pre-existing lint findings. CI now lints the newly added FBX importer, scene records and their tests using E4/E7/E9/F; no broad unrelated formatting sweep was made.

## What this proves

- Dependency installation works on Windows and Ubuntu for Python 3.12 and 3.13.
- All synthetic project tests pass in the four CI environments.
- The adapter tests exercise mesh import, skeletal weights, node binding, import flags, invalid mesh indices and unspecified animation tick-rate handling.

## What remains unverified

- No real Blender-exported FBX or the user's Tsuyu FBX has been run through this import path yet.
- Real-file FBX parser behavior, exact UV/material interpretation, embedded textures, real rig/bind-pose integrity and real animation timing remain acceptance gates.
- No FBX export/round-trip, viewport rendering, GPU skinning, physics solver, Unreal asset generation or UE4.27 editor import is implemented by this stage.

## Next acceptance action

On the user's Windows machine, install Python 3.12+, install the project using `pip install -e ".[dev]"`, set `KPL_TEST_FBX` to a small Blender-exported FBX and run `pytest tests/integration/test_real_fbx_import.py -q`. Then repeat with the Tsuyu FBX and compare counts against Blender before calling this importer production-ready.
