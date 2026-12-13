"""Animation clip records and deterministic local-pose sampling."""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(frozen=True)
class KeySeries:
    times: tuple[float, ...]
    values: tuple[tuple[float, ...], ...]

    def __post_init__(self) -> None:
        times = tuple(float(value) for value in self.times)
        values = tuple(tuple(float(component) for component in row) for row in self.values)
        if not times or len(times) != len(values):
            raise ValueError("Animation key times and values must have the same non-zero length.")
        if any(not row for row in values) or len({len(row) for row in values}) != 1:
            raise ValueError("Animation key values have inconsistent dimensions.")
        if len(values[0]) == 4 and any(
            math.sqrt(sum(component * component for component in row)) <= 1e-12
            for row in values
        ):
            raise ValueError("Rotation keys cannot contain a zero-length quaternion.")
        if not all(math.isfinite(value) for value in times):
            raise ValueError("Animation key times must be finite.")
        if not all(math.isfinite(component) for row in values for component in row):
            raise ValueError("Animation key values must be finite.")
        if any(right < left for left, right in zip(times, times[1:])):
            raise ValueError("Animation keys must be sorted by time.")
        object.__setattr__(self, "times", times)
        object.__setattr__(self, "values", values)

    @classmethod
    def from_assimp(cls, channel: Any, component: str, width: int) -> "KeySeries | None":
        times = np.asarray(getattr(channel, f"{component}_key_times"), dtype=float).reshape(-1)
        values = np.asarray(getattr(channel, f"{component}_key_values"), dtype=float).reshape(-1)
        if not len(times):
            return None
        if values.size != len(times) * width:
            raise ValueError(
                f"Animation channel {channel.node_name!r} has incomplete {component} keys."
            )
        values = values.reshape(len(times), width)
        return cls(
            tuple(float(value) for value in times),
            tuple(tuple(float(value) for value in row) for row in values),
        )

    @classmethod
    def from_dict(cls, data: dict, width: int) -> "KeySeries":
        if not isinstance(data, dict):
            raise ValueError("Animation key series must be an object.")
        series = cls(
            tuple(data["times"]),
            tuple(tuple(row) for row in data["values"]),
        )
        if any(len(row) != width for row in series.values):
            raise ValueError("Animation key series has invalid value dimensions.")
        return series

    def to_dict(self) -> dict:
        return {"times": list(self.times), "values": [list(row) for row in self.values]}


@dataclass(frozen=True)
class AnimationTrack:
    node_name: str
    positions: KeySeries | None
    rotations: KeySeries | None
    scales: KeySeries | None

    def __post_init__(self) -> None:
        if not str(self.node_name).strip():
            raise ValueError("Animation track node name cannot be empty.")
        if all(series is None for series in (self.positions, self.rotations, self.scales)):
            raise ValueError("Animation track must contain at least one key series.")
        for name, series, width in (
            ("positions", self.positions, 3),
            ("rotations", self.rotations, 4),
            ("scales", self.scales, 3),
        ):
            if series is not None and any(len(row) != width for row in series.values):
                raise ValueError(f"Animation track {name} must have {width} components.")
        if self.rotations is not None:
            if any(float(np.linalg.norm(row)) <= 1e-12 for row in self.rotations.values):
                raise ValueError("Rotation keys cannot contain a zero-length quaternion.")

    @classmethod
    def from_assimp(cls, channel: Any) -> "AnimationTrack":
        return cls(
            str(channel.node_name),
            KeySeries.from_assimp(channel, "position", 3),
            KeySeries.from_assimp(channel, "rotation", 4),
            KeySeries.from_assimp(channel, "scaling", 3),
        )

    @classmethod
    def from_dict(cls, data: dict) -> "AnimationTrack":
        return cls(
            str(data["node_name"]),
            KeySeries.from_dict(data["positions"], 3) if data.get("positions") else None,
            KeySeries.from_dict(data["rotations"], 4) if data.get("rotations") else None,
            KeySeries.from_dict(data["scales"], 3) if data.get("scales") else None,
        )

    def to_dict(self) -> dict:
        return {
            "node_name": self.node_name,
            "positions": self.positions.to_dict() if self.positions else None,
            "rotations": self.rotations.to_dict() if self.rotations else None,
            "scales": self.scales.to_dict() if self.scales else None,
        }


@dataclass(frozen=True)
class AnimationClip:
    name: str
    duration: float
    ticks_per_second: float
    tracks: tuple[AnimationTrack, ...]
    source_path: str = ""

    def __post_init__(self) -> None:
        duration = float(self.duration)
        ticks = float(self.ticks_per_second)
        tracks = tuple(self.tracks)
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Animation clip duration must be finite and positive.")
        if not math.isfinite(ticks) or ticks <= 0:
            raise ValueError("Animation ticks per second must be finite and positive.")
        if not tracks:
            raise ValueError("Animation clip must contain at least one track.")
        names = [track.node_name for track in tracks]
        if len(names) != len(set(names)):
            raise ValueError("Animation clip contains duplicate track node names.")
        object.__setattr__(self, "duration", duration)
        object.__setattr__(self, "ticks_per_second", ticks)
        object.__setattr__(self, "tracks", tracks)

    @property
    def duration_seconds(self) -> float:
        return self.duration

    @classmethod
    def from_assimp(cls, animation: Any, source_path: str = "") -> "AnimationClip":
        ticks = float(animation.ticks_per_second) or 25.0
        tracks = tuple(AnimationTrack.from_assimp(channel) for channel in animation.channels)
        key_end = max(
            (
                series.times[-1] / ticks
                for track in tracks
                for series in (track.positions, track.rotations, track.scales)
                if series is not None
            ),
            default=0.0,
        )
        duration = max(float(animation.duration) / ticks, key_end)
        return cls(
            str(animation.name or "Animation"),
            duration,
            ticks,
            tracks,
            str(source_path),
        )

    @classmethod
    def from_dict(cls, data: dict) -> "AnimationClip":
        ticks = float(data["ticks_per_second"])
        tracks = tuple(AnimationTrack.from_dict(track) for track in data["tracks"])
        return cls(
            str(data["name"]),
            float(data["duration"]),
            ticks,
            tracks,
            str(data.get("source_path", "")),
        )

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "duration": self.duration,
            "ticks_per_second": self.ticks_per_second,
            "source_path": self.source_path,
            "tracks": [track.to_dict() for track in self.tracks],
        }


def extract_animation_clips(animations: Any, source_path: str = "") -> list[AnimationClip]:
    return [AnimationClip.from_assimp(animation, source_path) for animation in animations or []]


def _normalized_bone_name(name: str) -> str:
    return "".join(character for character in str(name).casefold() if character.isalnum())


def build_bone_alias_map(source_track_names: Any, target_names: Any) -> dict[str, str]:
    targets = [str(name) for name in target_names]
    target_counts = {name: targets.count(name) for name in set(targets)}
    normalized_targets: dict[str, list[str]] = {}
    for name in targets:
        normalized_targets.setdefault(_normalized_bone_name(name), []).append(name)
    result = {}
    for source in {str(name) for name in source_track_names}:
        normalized = _normalized_bone_name(source)
        matches = normalized_targets.get(normalized, [])
        if len(matches) == 1 and target_counts.get(matches[0]) == 1:
            result[source] = matches[0]
    return result


def retarget_clip_to_rig(
    clip: AnimationClip, target_names: Any
) -> tuple[AnimationClip, list[str]]:
    aliases = build_bone_alias_map(
        (track.node_name for track in clip.tracks),
        target_names,
    )
    tracks = tuple(
        AnimationTrack(
            aliases[track.node_name], track.positions, track.rotations, track.scales
        )
        for track in clip.tracks
        if track.node_name in aliases
    )
    missing = sorted(track.node_name for track in clip.tracks if track.node_name not in aliases)
    if not tracks:
        raise ValueError("No animation tracks could be matched to the target rig.")
    return AnimationClip(clip.name, clip.duration, clip.ticks_per_second, tracks, clip.source_path), missing


def _sample_series(series: KeySeries | None, time: float, fallback: np.ndarray) -> np.ndarray:
    if series is None:
        return np.asarray(fallback, dtype=float).copy()
    times = np.asarray(series.times, dtype=float)
    values = np.asarray(series.values, dtype=float)
    if len(times) == 1 or time <= times[0]:
        return values[0].copy()
    if time >= times[-1]:
        return values[-1].copy()
    right = int(np.searchsorted(times, time, side="right"))
    left = right - 1
    span = times[right] - times[left]
    alpha = 0.0 if span <= 0 else (time - times[left]) / span
    if values.shape[1] == 4:
        return _slerp(values[left], values[right], alpha)
    return values[left] * (1.0 - alpha) + values[right] * alpha


def _slerp(first: Any, second: Any, alpha: float) -> np.ndarray:
    left = np.asarray(first, dtype=float)
    right = np.asarray(second, dtype=float)
    left_norm = float(np.linalg.norm(left))
    right_norm = float(np.linalg.norm(right))
    if left_norm <= 1e-12 or right_norm <= 1e-12:
        raise ValueError("Cannot interpolate a zero-length quaternion.")
    left = left / left_norm
    right = right / right_norm
    dot = float(np.dot(left, right))
    if dot < 0:
        right = -right
        dot = -dot
    if dot > 0.9995:
        result = left + alpha * (right - left)
        return result / max(float(np.linalg.norm(result)), 1e-12)
    angle = float(np.arccos(np.clip(dot, -1.0, 1.0)))
    sine = float(np.sin(angle))
    return (
        np.sin((1.0 - alpha) * angle) / sine * left
        + np.sin(alpha * angle) / sine * right
    )


def _quaternion_matrix(quaternion: Any) -> np.ndarray:
    values = np.asarray(quaternion, dtype=float)
    length = float(np.linalg.norm(values))
    if length <= 1e-12:
        raise ValueError("Cannot create a transform from a zero-length quaternion.")
    w, x, y, z = values / length
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def _matrix_quaternion(matrix: Any) -> np.ndarray:
    matrix = np.asarray(matrix, dtype=float)
    trace = float(np.trace(matrix))
    if trace > 0:
        scale = np.sqrt(trace + 1.0) * 2
        return np.array([
            0.25 * scale,
            (matrix[2, 1] - matrix[1, 2]) / scale,
            (matrix[0, 2] - matrix[2, 0]) / scale,
            (matrix[1, 0] - matrix[0, 1]) / scale,
        ])
    index = int(np.argmax(np.diag(matrix)))
    if index == 0:
        scale = np.sqrt(max(1.0 + matrix[0, 0] - matrix[1, 1] - matrix[2, 2], 0.0)) * 2
        return np.array([
            (matrix[2, 1] - matrix[1, 2]) / max(scale, 1e-12), 0.25 * scale,
            (matrix[0, 1] + matrix[1, 0]) / max(scale, 1e-12),
            (matrix[0, 2] + matrix[2, 0]) / max(scale, 1e-12),
        ])
    if index == 1:
        scale = np.sqrt(max(1.0 + matrix[1, 1] - matrix[0, 0] - matrix[2, 2], 0.0)) * 2
        return np.array([
            (matrix[0, 2] - matrix[2, 0]) / max(scale, 1e-12),
            (matrix[0, 1] + matrix[1, 0]) / max(scale, 1e-12),
            0.25 * scale, (matrix[1, 2] + matrix[2, 1]) / max(scale, 1e-12),
        ])
    scale = np.sqrt(max(1.0 + matrix[2, 2] - matrix[0, 0] - matrix[1, 1], 0.0)) * 2
    return np.array([
        (matrix[1, 0] - matrix[0, 1]) / max(scale, 1e-12),
        (matrix[0, 2] + matrix[2, 0]) / max(scale, 1e-12),
        (matrix[1, 2] + matrix[2, 1]) / max(scale, 1e-12), 0.25 * scale,
    ])


def _decompose_transform(matrix: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    matrix = np.asarray(matrix, dtype=float)
    if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
        raise ValueError("Skeleton local transform must be a finite 4x4 matrix.")
    linear = matrix[:3, :3].copy()
    scales = np.linalg.norm(linear, axis=0)
    scales = np.where(scales <= 1e-12, 1.0, scales)
    rotation = linear / scales
    if np.linalg.det(rotation) < 0:
        scales[0] *= -1
        rotation[:, 0] *= -1
    return matrix[:3, 3].copy(), _matrix_quaternion(rotation), scales


def sample_clip_local_transforms(
    clip: AnimationClip, nodes: Any, seconds: float
) -> dict[str, np.ndarray]:
    time = float(seconds)
    if not math.isfinite(time):
        raise ValueError("Animation sample time must be finite.")
    time = float(np.clip(time, 0.0, clip.duration)) * clip.ticks_per_second
    by_name = {}
    for node in nodes:
        name = str(node.get("name", ""))
        if not name:
            continue
        if name in by_name:
            raise ValueError(f"duplicate skeleton node name: {name!r}")
        by_name[name] = node
    result = {}
    for track in clip.tracks:
        node = by_name.get(track.node_name)
        if node is None:
            raise KeyError(f"Animation track references missing skeleton node: {track.node_name!r}")
        position, rotation, scale = _decompose_transform(node.get("local_transform", np.eye(4)))
        position = _sample_series(track.positions, time, position)
        rotation = _sample_series(track.rotations, time, rotation)
        scale = _sample_series(track.scales, time, scale)
        local = np.eye(4)
        local[:3, :3] = _quaternion_matrix(rotation) @ np.diag(scale)
        local[:3, 3] = position
        result[track.node_name] = local
    return result


def frame_to_seconds(frame: int, frames_per_second: float) -> float:
    fps = float(frames_per_second)
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("Frames per second must be finite and positive.")
    return int(frame) / fps


def seconds_to_frame(seconds: float, frames_per_second: float) -> int:
    value = float(seconds)
    fps = float(frames_per_second)
    if not math.isfinite(value) or not math.isfinite(fps) or fps <= 0:
        raise ValueError("Seconds must be finite and frames per second must be positive.")
    return math.floor(value * fps + 0.5 + 1e-12) if value >= 0 else math.ceil(value * fps - 0.5 - 1e-12)


def normalize_clip_time(seconds: float, duration: float, loop: bool) -> float:
    value = float(seconds)
    length = float(duration)
    if not math.isfinite(value) or not math.isfinite(length) or length <= 0:
        raise ValueError("Clip time and duration must be finite; duration must be positive.")
    if loop:
        return value % length
    return float(np.clip(value, 0.0, length))


def step_frame(frame: int, delta: int, frame_count: int, loop: bool) -> int:
    count = int(frame_count)
    if count <= 0:
        raise ValueError("Frame count must be positive.")
    next_frame = int(frame) + int(delta)
    if loop:
        return next_frame % count
    return min(max(next_frame, 0), count - 1)
