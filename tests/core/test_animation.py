from types import SimpleNamespace

import numpy as np
import pytest

from kawaii_physics_lab.core.animation import (
    AnimationClip, AnimationTrack, KeySeries, build_bone_alias_map,
    extract_animation_clips, frame_to_seconds, normalize_clip_time,
    retarget_clip_to_rig, sample_clip_local_transforms, seconds_to_frame,
    step_frame,
)


def make_clip(positions=None, rotations=None, scales=None, duration=1.0):
    track = AnimationTrack("Root", positions, rotations, scales)
    return AnimationClip("walk", duration, 1.0, (track,))


def test_key_series_roundtrip_and_rejects_invalid_dimensions_or_nonfinite_values():
    series = KeySeries((0.0, 1.0), ((0.0, 0.0, 0.0), (1.0, 2.0, 3.0)))
    assert KeySeries.from_dict(series.to_dict(), 3) == series
    with pytest.raises(ValueError):
        KeySeries.from_dict({"times": [0.0], "values": [[1.0, 2.0]]}, 3)
    with pytest.raises(ValueError):
        KeySeries((0.0,), ((float("nan"), 0.0, 0.0),))


def test_clip_roundtrip_preserves_tracks_and_source_metadata():
    clip = make_clip(KeySeries((0.0,), ((1.0, 2.0, 3.0),)))
    clip = AnimationClip(clip.name, clip.duration, clip.ticks_per_second, clip.tracks, "walk.fbx")
    assert AnimationClip.from_dict(clip.to_dict()) == clip


def test_sampling_interpolates_translation_and_scale():
    clip = make_clip(
        KeySeries((0.0, 1.0), ((0, 0, 0), (2, 4, 6))),
        scales=KeySeries((0.0, 1.0), ((1, 1, 1), (3, 3, 3))),
    )
    result = sample_clip_local_transforms(
        clip, [{"name": "Root", "local_transform": np.eye(4).tolist()}], 0.5
    )["Root"]
    assert np.allclose(result[:3, 3], [1, 2, 3])
    assert np.allclose(np.linalg.norm(result[:3, :3], axis=0), [2, 2, 2])


def test_sampling_uses_shortest_path_quaternion_slerp():
    clip = make_clip(rotations=KeySeries(
        (0.0, 1.0),
        ((1.0, 0.0, 0.0, 0.0), (-1.0, 0.0, 0.0, 0.0)),
    ))
    result = sample_clip_local_transforms(
        clip, [{"name": "Root", "local_transform": np.eye(4).tolist()}], 0.5
    )["Root"]
    assert np.allclose(result, np.eye(4), atol=1e-7)


def test_sampling_clamps_before_first_and_after_last_key():
    clip = make_clip(positions=KeySeries((0.25, 0.75), ((1, 2, 3), (4, 5, 6))))
    nodes = [{"name": "Root", "local_transform": np.eye(4).tolist()}]
    before = sample_clip_local_transforms(clip, nodes, -5)["Root"]
    after = sample_clip_local_transforms(clip, nodes, 5)["Root"]
    assert np.allclose(before[:3, 3], [1, 2, 3])
    assert np.allclose(after[:3, 3], [4, 5, 6])


def test_sampling_preserves_unanimated_transform_components():
    base = np.eye(4)
    base[:3, 3] = [4, 5, 6]
    clip = make_clip(positions=KeySeries((0.0,), ((1, 2, 3),)))
    result = sample_clip_local_transforms(
        clip, [{"name": "Root", "local_transform": base.tolist()}], 0.5
    )["Root"]
    assert np.allclose(result[:3, 3], [1, 2, 3])
    assert np.allclose(result[:3, :3], np.eye(3))


def test_sampling_rejects_duplicate_node_names_missing_tracks_and_nonfinite_time():
    clip = make_clip(positions=KeySeries((0.0,), ((0, 0, 0),)))
    node = {"name": "Root", "local_transform": np.eye(4).tolist()}
    with pytest.raises(ValueError, match="duplicado|duplicate"):
        sample_clip_local_transforms(clip, [node, node], 0.0)
    with pytest.raises(KeyError):
        sample_clip_local_transforms(clip, [], 0.0)
    with pytest.raises(ValueError):
        sample_clip_local_transforms(clip, [node], float("nan"))


def test_alias_mapping_only_accepts_unique_normalized_names():
    aliases = build_bone_alias_map(
        ["Hair_Bone_01", "Ambiguous", "Exact"],
        ["Hair Bone 01", "Ambiguous", "Ambiguous ", "Exact"],
    )
    assert aliases["Hair_Bone_01"] == "Hair Bone 01"
    assert aliases["Exact"] == "Exact"
    assert "Ambiguous" not in aliases


def test_empty_or_invalid_clips_are_rejected():
    with pytest.raises(ValueError):
        AnimationClip("empty", 1.0, 25.0, ())
    with pytest.raises(ValueError):
        AnimationClip("bad duration", 0.0, 25.0, (AnimationTrack("Root", None, None, None),))
    with pytest.raises(ValueError):
        AnimationClip("bad ticks", 1.0, 0.0, (AnimationTrack("Root", KeySeries((0.0,), ((0, 0, 0),)), None, None),))
    with pytest.raises(ValueError, match="at least one key series"):
        AnimationTrack("empty track", None, None, None)
    with pytest.raises(ValueError):
        KeySeries((0.0,), ((0.0, 0.0, 0.0, 0.0),))


def test_duplicate_key_times_choose_last_key_at_exact_duplicate_time():
    series = KeySeries((0.0, 0.5, 0.5, 1.0), ((0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0)))
    clip = make_clip(positions=series)
    result = sample_clip_local_transforms(
        clip, [{"name": "Root", "local_transform": np.eye(4).tolist()}], 0.5
    )["Root"]
    assert np.allclose(result[:3, 3], [2, 0, 0])


def test_zero_length_quaternion_is_rejected():
    with pytest.raises(ValueError, match="quaternion|cuaternion"):
        make_clip(rotations=KeySeries((0.0,), ((0.0, 0.0, 0.0, 0.0),)))


def test_frame_time_loop_and_step_boundaries_are_deterministic():
    assert frame_to_seconds(30, 30) == pytest.approx(1.0)
    assert seconds_to_frame(0.5, 30) == 15
    assert seconds_to_frame(0.5 / 30, 30) == 1
    assert seconds_to_frame(-0.5 / 30, 30) == -1
    assert normalize_clip_time(-1, 2, False) == 0
    assert normalize_clip_time(2, 2, False) == 2
    assert normalize_clip_time(2, 2, True) == 0
    assert normalize_clip_time(2.5, 2, True) == pytest.approx(0.5)
    assert step_frame(0, -1, 5, False) == 0
    assert step_frame(0, -1, 5, True) == 4
    assert step_frame(4, 1, 5, True) == 0


def test_assimp_like_animation_objects_can_be_adapted_without_assimp_import():
    channel = SimpleNamespace(
        node_name="Root",
        position_key_times=[0.0, 1.0], position_key_values=[[0, 0, 0], [1, 0, 0]],
        rotation_key_times=[], rotation_key_values=[],
        scaling_key_times=[], scaling_key_values=[],
    )
    animation = SimpleNamespace(name="Walk", duration=24.0, ticks_per_second=24.0, channels=[channel])
    clips = extract_animation_clips([animation], "walk.fbx")
    assert clips[0].duration_seconds == pytest.approx(1.0)
    assert clips[0].source_path == "walk.fbx"
