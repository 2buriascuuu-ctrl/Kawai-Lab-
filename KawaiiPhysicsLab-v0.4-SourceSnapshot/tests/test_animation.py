import os
from pathlib import Path

import numpy as np
import pytest

from kawaii_lab.animation import (
    AnimationClip,
    AnimationTrack,
    KeySeries,
    load_animation_clips,
    sample_clip_local_transforms,
    retarget_clip_to_rig,
)
from kawaii_lab.skin_loader import load_skinned_meshes
from kawaii_lab.skinning import compute_global_transforms, skin_vertices


def test_clip_evaluation_interpolates_translation_and_rotation_deterministically():
    clip = AnimationClip(
        name="walk",
        duration=1.0,
        ticks_per_second=1.0,
        tracks=(
            AnimationTrack(
                node_name="Root",
                positions=KeySeries((0.0, 1.0), ((0.0, 0.0, 0.0), (2.0, 0.0, 0.0))),
                rotations=KeySeries(
                    (0.0, 1.0),
                    ((1.0, 0.0, 0.0, 0.0), (np.sqrt(0.5), 0.0, 0.0, np.sqrt(0.5))),
                ),
                scales=None,
            ),
        ),
    )
    nodes = [{"name": "Root", "parent": "", "local_transform": np.eye(4).tolist()}]

    first = sample_clip_local_transforms(clip, nodes, 0.5)["Root"]
    repeated = sample_clip_local_transforms(clip, nodes, 0.5)["Root"]

    assert np.allclose(first, repeated)
    assert np.allclose(first[:3, 3], [1.0, 0.0, 0.0])
    assert np.allclose(first[:3, :3] @ first[:3, :3].T, np.eye(3), atol=1e-7)
    assert not np.allclose(first[:3, :3], np.eye(3))


def test_conservative_bone_retargeting_matches_normalized_names():
    clip = AnimationClip(
        name="walk",
        duration=1.0,
        ticks_per_second=24.0,
        tracks=(
            AnimationTrack(
                node_name="Hair_Bone_01",
                positions=KeySeries((0.0,), ((0.0, 0.0, 0.0),)),
                rotations=None,
                scales=None,
            ),
        ),
    )
    retargeted, missing = retarget_clip_to_rig(
        clip,
        ["Hair Bone 01", "Root"],
    )
    assert not missing
    assert retargeted.tracks[0].node_name == "Hair Bone 01"


def test_clip_evaluation_clamps_time_and_preserves_unanimated_components():
    base = np.eye(4)
    base[:3, 3] = [4.0, 5.0, 6.0]
    clip = AnimationClip(
        name="translate",
        duration=2.0,
        ticks_per_second=1.0,
        tracks=(
            AnimationTrack(
                node_name="Root",
                positions=KeySeries((0.0, 1.0), ((1.0, 2.0, 3.0), (2.0, 3.0, 4.0))),
                rotations=None,
                scales=None,
            ),
        ),
    )

    result = sample_clip_local_transforms(
        clip,
        [{"name": "Root", "parent": "", "local_transform": base.tolist()}],
        3.0,
    )["Root"]

    assert np.allclose(result[:3, 3], [2.0, 3.0, 4.0])
    assert np.allclose(result[:3, :3], np.eye(3))


def test_real_animated_skinned_asset_deforms_at_a_specific_frame():
    model_path = (
        os.environ.get("KPL_FBX_SOURCE_GLB")
        or os.environ.get("KPL_SKIN_TEST_FILE")
        or os.environ.get("KPL_FBX_TEST_FILE")
    )
    if not model_path or not Path(model_path).is_file():
        pytest.skip("No se proporcionó un modelo de prueba animado y skinneado.")
    clips, _scene = load_animation_clips(model_path)
    meshes, nodes = load_skinned_meshes(model_path)
    assert clips and meshes

    clip = clips[0]
    local_pose = sample_clip_local_transforms(clip, nodes, clip.duration_seconds * 0.5)
    pose = compute_global_transforms(nodes, local_overrides=local_pose)
    deformed = [skin_vertices(mesh, pose) for mesh in meshes]

    assert all(np.isfinite(vertices).all() for vertices in deformed)
    assert any(
        not np.allclose(vertices, mesh.rest_vertices, atol=1e-4)
        for mesh, vertices in zip(meshes, deformed)
    )


def test_fixed_timestep_preview_is_deterministic_and_reproducible():
    from kawaii_lab.physics_preview import FixedTimestepPreview

    rest = np.array([
        [0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0],
        [0.0, 0.0, 2.0],
    ], dtype=float)
    kwargs = {
        "damping": 0.1,
        "stiffness": 0.05,
        "gravity": (0.0, 0.0, -980.0),
        "wind": (0.0, 0.0, 0.0),
        "sphere_limits": [],
    }
    first = FixedTimestepPreview()
    first.reset(rest)
    first.advance(0.05, **kwargs)
    second = FixedTimestepPreview()
    second.reset(rest)
    second.advance(0.05, **kwargs)
    assert np.allclose(first.state.positions, second.state.positions)
    assert first.deterministic_digest() == second.deterministic_digest()


def test_real_character_chain_physics_updates_local_transforms():
    from kawaii_lab.physics_preview import (
        FixedTimestepPreview,
        collect_chain_bones,
        simulate_character_chain,
    )

    nodes = [
        {"name": "Root", "parent": "", "kind": "bone", "local_transform": np.eye(4).tolist()},
        {"name": "Hair1", "parent": "Root", "kind": "bone", "local_transform": np.eye(4).tolist()},
        {"name": "Hair2", "parent": "Hair1", "kind": "bone", "local_transform": np.eye(4).tolist()},
    ]
    rest_globals = compute_global_transforms(nodes)
    rest_globals["Hair1"][:3, 3] = [0, 0, 1]
    rest_globals["Hair2"][:3, 3] = [0, 0, 2]
    reference_globals = {name: matrix.copy() for name, matrix in rest_globals.items()}
    reference_globals["Hair1"][:3, 3] = [0.2, 0, 1]
    reference_globals["Hair2"][:3, 3] = [0.4, 0, 2]

    chain = collect_chain_bones(nodes, "Root")
    local, preview = simulate_character_chain(
        nodes,
        reference_globals,
        rest_globals,
        chain,
        params={"damping": 0.1, "stiffness": 0.05, "gravity_z": -980.0},
    )
    repeated_local, repeated_preview = simulate_character_chain(
        nodes,
        reference_globals,
        rest_globals,
        chain,
        params={"damping": 0.1, "stiffness": 0.05, "gravity_z": -980.0},
        state=FixedTimestepPreview(fixed_dt=1/60),
    )
    assert set(local) == set(chain)
    assert all(matrix.shape == (4, 4) for matrix in local.values())
    assert np.isfinite(preview.state.positions).all()

