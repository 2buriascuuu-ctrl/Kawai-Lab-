"""Validated sphere, capsule, and plane collision-limit records."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math


def _vector3(value, field_name: str) -> tuple[float, float, float]:
    try:
        vector = tuple(float(component) for component in value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must contain three finite numbers.") from exc
    if len(vector) != 3 or not all(math.isfinite(component) for component in vector):
        raise ValueError(f"{field_name} must contain three finite numbers.")
    return vector


@dataclass(frozen=True)
class Collider:
    name: str
    kind: str = "spherical"
    enabled: bool = True
    driving_bone: str = ""
    offset_location: tuple[float, float, float] = (0.0, 0.0, 0.0)
    offset_rotation: tuple[float, float, float] = (0.0, 0.0, 0.0)
    radius: float = 5.0
    length: float = 10.0
    limit_type: str = "Outer"

    def __post_init__(self) -> None:
        normalized_kind = str(self.kind).lower()
        if normalized_kind not in {"spherical", "capsule", "planar"}:
            raise ValueError(f"Unknown collider kind: {normalized_kind!r}")
        object.__setattr__(self, "kind", normalized_kind)
        object.__setattr__(self, "offset_location", _vector3(self.offset_location, "offset_location"))
        object.__setattr__(self, "offset_rotation", _vector3(self.offset_rotation, "offset_rotation"))
        for field_name in ("radius", "length"):
            try:
                dimension = float(getattr(self, field_name))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{field_name} must be a finite non-negative number.") from exc
            if not math.isfinite(dimension) or dimension < 0:
                raise ValueError(f"{field_name} must be a finite non-negative number.")
            object.__setattr__(self, field_name, dimension)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["offset_location"] = list(self.offset_location)
        data["offset_rotation"] = list(self.offset_rotation)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Collider":
        if not isinstance(data, dict):
            raise ValueError("Collider data must be a JSON object.")
        return cls(
            name=str(data.get("name", "Collider")),
            kind=str(data.get("kind", "spherical")),
            enabled=bool(data.get("enabled", True)),
            driving_bone=str(data.get("driving_bone", "")),
            offset_location=data.get("offset_location", (0.0, 0.0, 0.0)),
            offset_rotation=data.get("offset_rotation", (0.0, 0.0, 0.0)),
            radius=data.get("radius", 5.0),
            length=data.get("length", 10.0),
            limit_type=str(data.get("limit_type", "Outer")),
        )
