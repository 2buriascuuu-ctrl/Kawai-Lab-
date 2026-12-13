"""Proyecto y esquema de datos de Kawaii Physics Lab."""
from dataclasses import dataclass, field, asdict
from pathlib import Path
import datetime
import json
import os
import shutil
import tempfile
import uuid

SCHEMA_VERSION = 5
CURVE_PARAMETERS = (
    "damping", "stiffness", "world_damping_location",
    "world_damping_rotation", "collision_radius", "limit_angle",
)


def default_curves():
    # Kawaii Physics evalúa las curvas en la posición normalizada de cada hueso.
    return {name: [{"x": 0.0, "y": 1.0}, {"x": 1.0, "y": 1.0}]
            for name in CURVE_PARAMETERS}


def default_params():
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


@dataclass
class Project:
    name: str = "Proyecto sin título"
    model_path: str = ""
    groups: list = field(default_factory=list)
    version: int = SCHEMA_VERSION
    project_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created: str = field(default_factory=lambda: datetime.datetime.now().isoformat(timespec="seconds"))
    modified: str = field(default_factory=lambda: datetime.datetime.now().isoformat(timespec="seconds"))
    notes: str = ""
    bone_rotations: dict = field(default_factory=dict)
    animation_paths: list = field(default_factory=list)
    colliders: list = field(default_factory=list)
    presets: list = field(default_factory=list)
    global_physics: dict = field(default_factory=dict)
    simulation_config: dict = field(default_factory=dict)
    layout_state: dict = field(default_factory=dict)
    viewport_state: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        groups = []
        for raw in data.get("groups", []):
            gdata = dict(raw)
            old_params = dict(gdata.get("params") or {})
            # Migraciones de proyectos v0.1/v0.2.
            if "radius" in old_params and "collision_radius" not in old_params:
                old_params["collision_radius"] = old_params.pop("radius")
            if ("reset_bone_transform_when_bone_lost" in old_params
                    and "reset_bone_transform_when_bone_not_found" not in old_params):
                old_params["reset_bone_transform_when_bone_not_found"] = old_params.pop(
                    "reset_bone_transform_when_bone_lost")
            params = default_params()
            params.update(old_params)
            gdata["params"] = params
            curves = default_curves()
            curves.update(gdata.get("curves") or {})
            gdata["curves"] = curves
            gdata.setdefault("bones", [])
            gdata.setdefault("exclude_bones", [])
            gdata.setdefault("notes", "")
            gdata.setdefault("override_keys", [])
            groups.append(PhysicsGroup(**gdata))
        return cls(
            name=data.get("name", "Proyecto"),
            model_path=data.get("model_path", ""),
            groups=groups,
            version=SCHEMA_VERSION,
            project_id=data.get("project_id", str(uuid.uuid4())),
            created=data.get("created", ""),
            modified=data.get("modified", ""),
            notes=data.get("notes", ""),
            bone_rotations={str(k): [float(v) for v in values] for k, values in (data.get("bone_rotations") or {}).items() if len(values) == 3},
            animation_paths=[str(path) for path in data.get("animation_paths", [])],
            colliders=[dict(value) for value in (data.get("colliders") or [])],
            presets=[dict(value) for value in (data.get("presets") or [])],
            global_physics=dict(data.get("global_physics") or {}),
            simulation_config=dict(data.get("simulation_config") or {}),
            layout_state=dict(data.get("layout_state") or {}),
            viewport_state=dict(data.get("viewport_state") or {}),
        )

    def save(self, path, backup_dir=None):
        """Guardar de forma atómica; opcionalmente conserva copias de versiones previas."""
        self.modified = datetime.datetime.now().isoformat(timespec="seconds")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and backup_dir is not None:
            backup_root = Path(backup_dir)
            backup_root.mkdir(parents=True, exist_ok=True)
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = backup_root / f"{path.stem}_{stamp}{path.suffix}"
            shutil.copy2(path, backup_path)
            backups = sorted(backup_root.glob(f"{path.stem}_*{path.suffix}"), key=lambda item: item.stat().st_mtime)
            for old_backup in backups[:-20]:
                try:
                    old_backup.unlink()
                except OSError:
                    pass
        payload = json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
        fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise
        return path

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        source_version = int(data.get("version", 1))
        if source_version > SCHEMA_VERSION:
            raise ValueError("Este proyecto fue creado con una versión más nueva de Kawaii Physics Lab.")
        return cls.from_dict(data)
