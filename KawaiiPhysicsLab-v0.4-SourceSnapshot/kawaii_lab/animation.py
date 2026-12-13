"""FBX animation clip extraction and deterministic pose evaluation."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class KeySeries:
    times: tuple[float, ...]
    values: tuple[tuple[float, ...], ...]

    @classmethod
    def from_assimp(cls, channel, component: str, width: int):
        times = np.asarray(getattr(channel, f"{component}_key_times"), dtype=float).reshape(-1)
        values = np.asarray(getattr(channel, f"{component}_key_values"), dtype=float).reshape(-1)
        if not len(times):
            return None
        if values.size != len(times) * width:
            raise ValueError(
                f"El canal {channel.node_name!r} contiene claves {component} incompletas."
            )
        values = values.reshape(len(times), width)
        if not np.isfinite(times).all() or not np.isfinite(values).all():
            raise ValueError(f"El canal {channel.node_name!r} contiene claves no finitas.")
        if np.any(np.diff(times) < 0):
            raise ValueError(f"Las claves {component} de {channel.node_name!r} no están ordenadas.")
        return cls(
            tuple(float(value) for value in times),
            tuple(tuple(float(value) for value in row) for row in values),
        )

    @classmethod
    def from_dict(cls, data, width: int):
        times = tuple(float(value) for value in data["times"])
        values = tuple(tuple(float(value) for value in row) for row in data["values"])
        if len(times) != len(values) or any(len(row) != width for row in values):
            raise ValueError("La serie de claves de animación tiene dimensiones inválidas.")
        if not np.isfinite(times).all() or not np.isfinite(values).all():
            raise ValueError("La serie de claves de animación contiene valores no finitos.")
        if any(right < left for left, right in zip(times, times[1:])):
            raise ValueError("Las claves de animación deben estar ordenadas por tiempo.")
        return cls(times, values)

    def to_dict(self):
        return {"times": list(self.times), "values": [list(row) for row in self.values]}


@dataclass(frozen=True)
class AnimationTrack:
    node_name: str
    positions: KeySeries | None
    rotations: KeySeries | None
    scales: KeySeries | None

    @classmethod
    def from_assimp(cls, channel):
        return cls(
            str(channel.node_name),
            KeySeries.from_assimp(channel, "position", 3),
            KeySeries.from_assimp(channel, "rotation", 4),
            KeySeries.from_assimp(channel, "scaling", 3),
        )

    @classmethod
    def from_dict(cls, data):
        return cls(
            str(data["node_name"]),
            KeySeries.from_dict(data["positions"], 3) if data.get("positions") else None,
            KeySeries.from_dict(data["rotations"], 4) if data.get("rotations") else None,
            KeySeries.from_dict(data["scales"], 3) if data.get("scales") else None,
        )

    def to_dict(self):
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

    @property
    def duration_seconds(self):
        return self.duration

    @classmethod
    def from_assimp(cls, animation, source_path=""):
        ticks = float(animation.ticks_per_second) or 25.0
        tracks = tuple(AnimationTrack.from_assimp(channel) for channel in animation.channels)
        key_end = max(
            (
                series.times[-1] / ticks
                for track in tracks
                for series in (track.positions, track.rotations, track.scales)
                if series is not None and series.times
            ),
            default=0.0,
        )
        duration = max(float(animation.duration) / ticks, key_end)
        if not np.isfinite(duration) or duration <= 0 or not tracks:
            raise ValueError(f"El clip {animation.name!r} no contiene una duración o pistas válidas.")
        return cls(
            str(animation.name or "Animation"),
            duration,
            ticks,
            tracks,
            str(source_path),
        )

    @classmethod
    def from_dict(cls, data):
        duration = float(data["duration"])
        ticks = float(data.get("ticks_per_second", 25.0))
        tracks = tuple(AnimationTrack.from_dict(track) for track in data["tracks"])
        if not np.isfinite(duration) or duration <= 0 or not tracks:
            raise ValueError("El clip de animación guardado no es válido.")
        if not np.isfinite(ticks) or ticks <= 0:
            raise ValueError("La frecuencia de ticks de animación no es válida.")
        return cls(str(data["name"]), duration, ticks, tracks, str(data.get("source_path", "")))

    def to_dict(self):
        return {
            "name": self.name,
            "duration": self.duration,
            "ticks_per_second": self.ticks_per_second,
            "source_path": self.source_path,
            "tracks": [track.to_dict() for track in self.tracks],
        }


def extract_animation_clips(animations, source_path=""):
    return [AnimationClip.from_assimp(animation, source_path) for animation in animations or []]


def build_bone_alias_map(source_track_names, target_names):
    """Build conservative exact/normalized aliases for compatible rigs."""
    target = {str(name): str(name) for name in target_names}
    result = {}
    for source in {str(name) for name in source_track_names}:
        if source in target:
            result[source] = source
            continue
        source_norm = "".join(ch for ch in source.casefold() if ch.isalnum())
        matches = []
        for name in target:
            name_norm = "".join(ch for ch in name.casefold() if ch.isalnum())
            if source_norm == name_norm:
                matches.append(name)
        if len(matches) == 1:
            result[source] = matches[0]
    return result


def retarget_clip_to_rig(clip, target_names):
    aliases = build_bone_alias_map(
        (track.node_name for track in clip.tracks),
        target_names,
    )
    retargeted_tracks = tuple(
        AnimationTrack(
            node_name=aliases.get(track.node_name, track.node_name),
            positions=track.positions,
            rotations=track.rotations,
            scales=track.scales,
        )
        for track in clip.tracks
        if track.node_name in aliases
    )
    missing = sorted(
        track.node_name for track in clip.tracks
        if track.node_name not in aliases
    )
    return AnimationClip(
        name=clip.name,
        duration=clip.duration,
        ticks_per_second=clip.ticks_per_second,
        tracks=retargeted_tracks,
        source_path=clip.source_path,
    ), missing


def load_animation_clips(path):
    source_path = Path(path).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"No existe el archivo de animación: {source_path}")
    try:
        import assimp_py
    except ImportError as exc:
        raise RuntimeError("Falta assimp_py; reinstala Kawaii Physics Lab.") from exc
    flags = assimp_py.Process_ValidateDataStructure
    scene = assimp_py.import_file(str(source_path), flags)
    if scene is None or not scene.animations:
        raise ValueError(f"El archivo no contiene clips de animación: {source_path.name}")
    return extract_animation_clips(scene.animations, str(source_path)), scene


def _sample_series(series: KeySeries, time: float, fallback):
    if series is None:
        return np.asarray(fallback, dtype=float)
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


def _slerp(first, second, alpha):
    left = np.asarray(first, dtype=float)
    right = np.asarray(second, dtype=float)
    left /= max(float(np.linalg.norm(left)), 1e-12)
    right /= max(float(np.linalg.norm(right)), 1e-12)
    dot = float(np.dot(left, right))
    if dot < 0:
        right = -right
        dot = -dot
    if dot > 0.9995:
        result = left + alpha * (right - left)
        return result / max(float(np.linalg.norm(result)), 1e-12)
    angle = np.arccos(np.clip(dot, -1.0, 1.0))
    sine = np.sin(angle)
    return (
        np.sin((1.0 - alpha) * angle) / sine * left
        + np.sin(alpha * angle) / sine * right
    )


def _quaternion_matrix(quaternion):
    w, x, y, z = np.asarray(quaternion, dtype=float)
    length = max(float(np.linalg.norm([w, x, y, z])), 1e-12)
    w, x, y, z = np.asarray([w, x, y, z], dtype=float) / length
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def _matrix_quaternion(matrix):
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
            (matrix[2, 1] - matrix[1, 2]) / max(scale, 1e-12),
            0.25 * scale,
            (matrix[0, 1] + matrix[1, 0]) / max(scale, 1e-12),
            (matrix[0, 2] + matrix[2, 0]) / max(scale, 1e-12),
        ])
    if index == 1:
        scale = np.sqrt(max(1.0 + matrix[1, 1] - matrix[0, 0] - matrix[2, 2], 0.0)) * 2
        return np.array([
            (matrix[0, 2] - matrix[2, 0]) / max(scale, 1e-12),
            (matrix[0, 1] + matrix[1, 0]) / max(scale, 1e-12),
            0.25 * scale,
            (matrix[1, 2] + matrix[2, 1]) / max(scale, 1e-12),
        ])
    scale = np.sqrt(max(1.0 + matrix[2, 2] - matrix[0, 0] - matrix[1, 1], 0.0)) * 2
    return np.array([
        (matrix[1, 0] - matrix[0, 1]) / max(scale, 1e-12),
        (matrix[0, 2] + matrix[2, 0]) / max(scale, 1e-12),
        (matrix[1, 2] + matrix[2, 1]) / max(scale, 1e-12),
        0.25 * scale,
    ])


def _decompose_transform(matrix):
    matrix = np.asarray(matrix, dtype=float)
    if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
        raise ValueError("La transformación local del esqueleto debe ser 4x4 y finita.")
    linear = matrix[:3, :3].copy()
    scales = np.linalg.norm(linear, axis=0)
    if np.any(scales <= 1e-12):
        scales = np.where(scales <= 1e-12, 1.0, scales)
    rotation = linear / scales
    if np.linalg.det(rotation) < 0:
        scales[0] *= -1
        rotation[:, 0] *= -1
    return matrix[:3, 3].copy(), _matrix_quaternion(rotation), scales


def sample_clip_local_transforms(clip: AnimationClip, nodes, seconds: float):
    """Evaluate exact local node matrices at a clip time, clamped to its duration."""
    time = float(seconds)
    if not np.isfinite(time):
        raise ValueError("El tiempo del clip debe ser finito.")
    time = float(np.clip(time, 0.0, clip.duration)) * clip.ticks_per_second
    by_name = {}
    for node in nodes:
        name = str(node.get("name", ""))
        if not name:
            continue
        if name in by_name:
            raise ValueError(f"Nombre de nodo duplicado en el esqueleto: {name!r}")
        by_name[name] = node
    result = {}
    for track in clip.tracks:
        node = by_name.get(track.node_name)
        if node is None:
            raise KeyError(f"El clip referencia un nodo ausente en el esqueleto: {track.node_name!r}")
        position, rotation, scale = _decompose_transform(node.get("local_transform", np.eye(4)))
        position = _sample_series(track.positions, time, position)
        rotation = _sample_series(track.rotations, time, rotation)
        scale = _sample_series(track.scales, time, scale)
        local = np.eye(4)
        local[:3, :3] = _quaternion_matrix(rotation) @ np.diag(scale)
        local[:3, 3] = position
        result[track.node_name] = local
    return result
