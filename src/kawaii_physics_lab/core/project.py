"""Versioned .kplab project document and safe persistence helpers."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import datetime as _datetime
import json
import os
from pathlib import Path
import shutil
import tempfile
import uuid

SCHEMA_VERSION = 5
CURVE_PARAMETERS = (
    "damping", "stiffness", "world_damping_location",
    "world_damping_rotation", "collision_radius", "limit_angle",
)


def default_curves() -> dict:
    return {
        name: [{"x": 0.0, "y": 1.0}, {"x": 1.0, "y": 1.0}]
        for name in CURVE_PARAMETERS
    }


def default_params() -> dict:
    return {
        "damping": 0.1,
        "stiffness": 0.05,
        "world_damping_location": 0.8,
        "world_damping_rotation": 0.8,
        "collision_radius": 3.0,
        "limit_angle": 0.0,
        "target_frame_rate": 60,
        "warm_up_frames": 0,
        "teleport_distance_threshold": 300.0,
        "teleport_rotation_threshold": 10.0,
        "dummy_bone_length": 0.0,
        "bone_forward_axis": "+X",
        "update_physics_settings_in_game": True,
        "reset_bone_transform_when_bone_not_found": False,
        "planar_constraint": "Disabled",
        "gravity_x": 0.0,
        "gravity_y": 0.0,
        "gravity_z": 0.0,
        "gravity_scale": 1.0,
        "wind_enabled": False,
        "wind_scale": 1.0,
    }


@dataclass
class PhysicsGroup:
    name: str = "Nuevo grupo"
    root_bone: str = ""
    bones: list = field(default_factory=list)
    exclude_bones: list = field(default_factory=list)
    params: dict = field(default_factory=default_params)
    curves: dict = field(default_factory=default_curves)
    notes: str = ""
    override_keys: list = field(default_factory=list)

    def __post_init__(self) -> None:
        merged_params = default_params()
        merged_params.update(self.params or {})
        self.params = merged_params
        merged_curves = default_curves()
        merged_curves.update(self.curves or {})
        self.curves = merged_curves


@dataclass
class Project:
    name: str = "Proyecto sin título"
    model_path: str = ""
    groups: list[PhysicsGroup] = field(default_factory=list)
    version: int = SCHEMA_VERSION
    project_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created: str = field(default_factory=lambda: _datetime.datetime.now().isoformat(timespec="seconds"))
    modified: str = field(default_factory=lambda: _datetime.datetime.now().isoformat(timespec="seconds"))
    notes: str = ""
    bone_rotations: dict = field(default_factory=dict)
    animation_paths: list = field(default_factory=list)
    colliders: list = field(default_factory=list)
    presets: list = field(default_factory=list)
    global_physics: dict = field(default_factory=dict)
    simulation_config: dict = field(default_factory=dict)
    layout_state: dict = field(default_factory=dict)
    viewport_state: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        if not isinstance(data, dict):
            raise ValueError("The project document root must be a JSON object.")
        try:
            source_version = int(data.get("version", 1))
        except (TypeError, ValueError) as exc:
            raise ValueError("The project schema version must be an integer.") from exc
        if source_version > SCHEMA_VERSION:
            raise ValueError(
                "This project was created with a newer version of Kawaii Physics Lab."
            )
        if source_version < 1:
            raise ValueError("The project schema version must be positive.")

        groups = []
        raw_groups = data.get("groups", [])
        if not isinstance(raw_groups, list):
            raise ValueError("Project groups must be a list.")
        for raw in raw_groups:
            if not isinstance(raw, dict):
                raise ValueError("Each project group must be a JSON object.")
            group_data = dict(raw)
            old_params = dict(group_data.get("params") or {})
            if "radius" in old_params and "collision_radius" not in old_params:
                old_params["collision_radius"] = old_params.pop("radius")
            if (
                "reset_bone_transform_when_bone_lost" in old_params
                and "reset_bone_transform_when_bone_not_found" not in old_params
            ):
                old_params["reset_bone_transform_when_bone_not_found"] = old_params.pop(
                    "reset_bone_transform_when_bone_lost"
                )
            params = default_params()
            params.update(old_params)
            curves = default_curves()
            curves.update(group_data.get("curves") or {})
            group_data["params"] = params
            group_data["curves"] = curves
            group_data.setdefault("bones", [])
            group_data.setdefault("exclude_bones", [])
            group_data.setdefault("notes", "")
            group_data.setdefault("override_keys", [])
            try:
                groups.append(PhysicsGroup(**group_data))
            except TypeError as exc:
                raise ValueError(f"Unsupported project group fields: {exc}") from exc

        bone_rotations = {}
        for key, values in (data.get("bone_rotations") or {}).items():
            if isinstance(values, (list, tuple)) and len(values) == 3:
                bone_rotations[str(key)] = [float(value) for value in values]

        return cls(
            name=str(data.get("name", "Proyecto")),
            model_path=str(data.get("model_path", "")),
            groups=groups,
            version=SCHEMA_VERSION,
            project_id=str(data.get("project_id", uuid.uuid4())),
            created=str(data.get("created", "")),
            modified=str(data.get("modified", "")),
            notes=str(data.get("notes", "")),
            bone_rotations=bone_rotations,
            animation_paths=[str(path) for path in data.get("animation_paths", [])],
            colliders=[dict(value) for value in (data.get("colliders") or [])],
            presets=[dict(value) for value in (data.get("presets") or [])],
            global_physics=dict(data.get("global_physics") or {}),
            simulation_config=dict(data.get("simulation_config") or {}),
            layout_state=dict(data.get("layout_state") or {}),
            viewport_state=dict(data.get("viewport_state") or {}),
        )

    def save(self, path: str | Path, backup_dir: str | Path | None = None) -> Path:
        """Save atomically; optionally retain the 20 newest previous versions."""
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and backup_dir is not None:
            backup_root = Path(backup_dir)
            backup_root.mkdir(parents=True, exist_ok=True)
            stamp = _datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            backup_path = backup_root / f"{destination.stem}_{stamp}{destination.suffix}"
            shutil.copy2(destination, backup_path)
            backups = sorted(
                backup_root.glob(f"{destination.stem}_*{destination.suffix}"),
                key=lambda item: item.stat().st_mtime_ns,
            )
            for old_backup in backups[:-20]:
                try:
                    old_backup.unlink()
                except OSError:
                    pass

        self.modified = _datetime.datetime.now().isoformat(timespec="seconds")
        payload = json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=destination.name + ".", suffix=".tmp", dir=str(destination.parent)
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, destination)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
        return destination

    @classmethod
    def load(cls, path: str | Path) -> "Project":
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid .kplab JSON document: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("The project document root must be a JSON object.")
        return cls.from_dict(data)
