"""Backward-compatible collision-limit project records and Unreal serialization data."""
from __future__ import annotations

from dataclasses import dataclass, asdict, field


@dataclass
class Collider:
    name: str
    kind: str = "spherical"
    enabled: bool = True
    driving_bone: str = ""
    offset_location: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    offset_rotation: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    radius: float = 5.0
    length: float = 10.0
    limit_type: str = "Outer"

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        data = dict(data or {})
        kind = str(data.get("kind", "spherical")).lower()
        if kind not in ("spherical", "capsule", "planar"):
            raise ValueError(f"Tipo de colisión desconocido: {kind!r}")
        return cls(
            name=str(data.get("name", "Collider")),
            kind=kind,
            enabled=bool(data.get("enabled", True)),
            driving_bone=str(data.get("driving_bone", "")),
            offset_location=[
                float(value) for value in data.get("offset_location", [0.0, 0.0, 0.0])
            ],
            offset_rotation=[
                float(value) for value in data.get("offset_rotation", [0.0, 0.0, 0.0])
            ],
            radius=max(0.0, float(data.get("radius", 5.0))),
            length=max(0.0, float(data.get("length", 10.0))),
            limit_type=str(data.get("limit_type", "Outer")),
        )
