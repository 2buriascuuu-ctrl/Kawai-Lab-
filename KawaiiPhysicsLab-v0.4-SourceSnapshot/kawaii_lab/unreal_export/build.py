"""Translate project groups to AnimNode_KawaiiPhysics properties validated per plugin profile."""
from __future__ import annotations

from dataclasses import dataclass, field
import math

from kawaii_lab.unreal_export import ue_text as ue
from kawaii_lab.unreal_export.profiles import ExportProfile

SETTINGS_MAP = (
    ("damping", "Damping", 1.0),
    ("stiffness", "Stiffness", 1.0),
    ("world_damping_location", "WorldDampingLocation", 1.0),
    ("world_damping_rotation", "WorldDampingRotation", 1.0),
    ("collision_radius", "Radius", None),
    ("limit_angle", "LimitAngle", None),
)
CURVE_MAP = {
    "damping": "DampingCurveData",
    "stiffness": "StiffnessCurveData",
    "world_damping_location": "WorldDampingLocationCurveData",
    "world_damping_rotation": "WorldDampingRotationCurveData",
    "collision_radius": "RadiusCurveData",
    "limit_angle": "LimitAngleCurveData",
}
AXIS_MAP = {
    "+X": "X_Positive", "-X": "X_Negative",
    "+Y": "Y_Positive", "-Y": "Y_Negative",
    "+Z": "Z_Positive", "-Z": "Z_Negative",
}
PLANAR_MAP = {"disabled": "None", "none": "None", "x": "X", "y": "Y", "z": "Z"}
PREVIEW_ONLY = {
    "gravity_scale": "Solo preview local; el plugin usa Gravity (vector en cm/s²) como parámetro independiente.",
}


class ExportError(ValueError):
    """Project data that cannot be exported without producing an invalid node."""


@dataclass
class NodeExport:
    group_name: str
    root_bone: str
    exclude_bones: list
    properties: dict = field(default_factory=dict)
    skipped: list = field(default_factory=list)


def _num(group_name, key, value, minimum=0.0, maximum=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ExportError(f"[{group_name}] {key}: no es un número ({value!r})") from None
    if (
        not math.isfinite(number)
        or (minimum is not None and number < minimum)
        or (maximum is not None and number > maximum)
    ):
        bounds = (
            f"entre {minimum} y {maximum}"
            if minimum is not None and maximum is not None
            else f">= {minimum}" if minimum is not None
            else f"<= {maximum}" if maximum is not None
            else "en un rango válido"
        )
        raise ExportError(
            f"[{group_name}] {key}: valor inválido ({value!r}); debe ser finito y {bounds}"
        )
    return number


def _curve_is_flat_one(points):
    return all(abs(float(point["y"]) - 1.0) < 1e-9 for point in points)


def _build_group(group, profile: ExportProfile, project=None) -> NodeExport:
    group_name = str(group.name)
    root_bone = str(group.root_bone)
    if not root_bone.strip():
        raise ExportError(f"[{group_name}] no tiene hueso raíz (RootBone).")
    try:
        ue.quote_bone_name(root_bone)
        excludes = [str(bone) for bone in group.exclude_bones]
        for bone in excludes:
            ue.quote_bone_name(bone)
    except ValueError as exc:
        raise ExportError(f"[{group_name}] {exc}") from None

    output = NodeExport(group_name, root_bone, excludes)
    params = dict(group.params)

    settings = []
    for key, property_name, maximum in SETTINGS_MAP:
        if key not in params:
            continue
        if property_name not in profile.physics_settings_properties:
            output.skipped.append((key, f"{property_name} no existe en PhysicsSettings de {profile.plugin_version}"))
            params.pop(key)
            continue
        settings.append((
            property_name,
            ue.fmt_float(_num(group_name, key, params.pop(key), maximum=maximum)),
        ))
    if settings:
        output.properties["PhysicsSettings"] = ue.struct(settings)

    def put(key, property_name, value):
        if property_name not in profile.node_properties:
            output.skipped.append((key, f"{property_name} no existe en {profile.plugin_version}"))
            return False
        output.properties[property_name] = value
        return True

    gravity = [
        _num(
            group_name,
            f"gravity_{axis.lower()}",
            params.pop(f"gravity_{axis.lower()}", 0.0),
            minimum=None,
        )
        for axis in ("X", "Y", "Z")
    ]
    put("gravity", "Gravity", ue.struct([
        (axis, ue.fmt_float(value))
        for axis, value in zip(("X", "Y", "Z"), gravity)
    ]))
    if "wind_enabled" in params:
        put("wind_enabled", "bEnableWind", ue.fmt_bool(params.pop("wind_enabled")))
    if "wind_scale" in params:
        put(
            "wind_scale", "WindScale",
            ue.fmt_float(_num(group_name, "wind_scale", params.pop("wind_scale"))),
        )
    if project is not None:
        colliders = getattr(project, "colliders", []) or []
        spherical = []
        capsule = []
        planar = []
        for index, raw in enumerate(colliders):
            if not isinstance(raw, dict):
                continue
            if not bool(raw.get("enabled", True)):
                continue
            kind = str(raw.get("kind", "spherical")).lower()
            name = str(raw.get("name", f"Collider_{index + 1}"))
            driving_bone = str(raw.get("driving_bone", "")).strip()
            bone_field = (
                f"(BoneName={ue.quote_bone_name(driving_bone)})"
                if driving_bone else ""
            )
            offset_location = ue.fmt_vector(raw.get("offset_location", [0, 0, 0]))
            offset_rotation = ue.fmt_rotator(raw.get("offset_rotation", [0, 0, 0]))
            base_fields = []
            if bone_field:
                base_fields.append(f"DrivingBone={bone_field}")
            base_fields.extend([
                f"OffsetLocation={offset_location}",
                f"OffsetRotation={offset_rotation}",
                "bEnable=True",
            ])
            if kind == "spherical":
                limit_type = str(raw.get("limit_type", "Outer"))
                if limit_type not in ("Outer", "Inner"):
                    raise ExportError(f"[{group_name}] collider {name}: LimitType inválido.")
                base_fields.extend([
                    f"Radius={ue.fmt_float(max(0.0, float(raw.get('radius', 5.0))))}",
                    f"LimitType=ESphericalLimitType::{limit_type}",
                ])
                spherical.append("(" + ",".join(base_fields) + ")")
            elif kind == "capsule":
                base_fields.extend([
                    f"Radius={ue.fmt_float(max(0.0, float(raw.get('radius', 5.0))))}",
                    f"Length={ue.fmt_float(max(0.0, float(raw.get('length', 10.0))))}",
                ])
                capsule.append("(" + ",".join(base_fields) + ")")
            elif kind == "planar":
                planar.append("(" + ",".join(base_fields) + ")")
        if spherical and put("spherical_limits", "SphericalLimits", "(" + ",".join(spherical) + ")"):
            pass
        if capsule and put("capsule_limits", "CapsuleLimits", "(" + ",".join(capsule) + ")"):
            pass
        if planar and put("planar_limits", "PlanarLimits", "(" + ",".join(planar) + ")"):
            pass
        world_collision = dict(project.simulation_config).get("world_collision", False) if getattr(project, "simulation_config", None) else False
        ignore_self = dict(project.simulation_config).get("ignore_self_collision", True) if getattr(project, "simulation_config", None) else True
        put("allow_world_collision", "bAllowWorldCollision", ue.fmt_bool(world_collision))
        put("ignore_self_component", "bIgnoreSelfComponent", ue.fmt_bool(ignore_self))
    if "warm_up_frames" in params:
        warm_up = _num(
            group_name, "warm_up_frames", params.pop("warm_up_frames"),
            minimum=0,
        )
        if not warm_up.is_integer():
            raise ExportError(f"[{group_name}] warm_up_frames debe ser un entero.")
        put("warm_up_frames", "WarmUpFrames", ue.fmt_int(warm_up))

    if "dummy_bone_length" in params:
        put("dummy_bone_length", "DummyBoneLength",
            ue.fmt_float(_num(group_name, "dummy_bone_length", params.pop("dummy_bone_length"))))
    if "bone_forward_axis" in params:
        raw = str(params.pop("bone_forward_axis"))
        if raw not in AXIS_MAP:
            raise ExportError(f"[{group_name}] bone_forward_axis desconocido: {raw!r}")
        put("bone_forward_axis", "BoneForwardAxis", AXIS_MAP[raw])
    if "planar_constraint" in params:
        raw = str(params.pop("planar_constraint")).lower()
        if raw not in PLANAR_MAP:
            raise ExportError(f"[{group_name}] planar_constraint desconocido: {raw!r}")
        put("planar_constraint", "PlanarConstraint", PLANAR_MAP[raw])
    for key, property_name in (
        ("update_physics_settings_in_game", "bUpdatePhysicsSettingsInGame"),
        ("reset_bone_transform_when_bone_not_found", "ResetBoneTransformWhenBoneNotFound"),
    ):
        if key in params:
            put(key, property_name, ue.fmt_bool(params.pop(key)))
    for key, property_name in (
        ("teleport_distance_threshold", "TeleportDistanceThreshold"),
        ("teleport_rotation_threshold", "TeleportRotationThreshold"),
    ):
        if key in params:
            number = _num(group_name, key, params.pop(key))
            put(key, property_name, ue.fmt_float(number))
    if "target_frame_rate" in params:
        fps_value = _num(group_name, "target_frame_rate", params.pop("target_frame_rate"), minimum=1)
        if not fps_value.is_integer():
            raise ExportError(f"[{group_name}] target_frame_rate debe ser un entero.")
        if put("target_frame_rate", "TargetFramerate", ue.fmt_int(fps_value)):
            if profile.has("OverrideTargetFramerate"):
                output.properties["OverrideTargetFramerate"] = ue.fmt_bool(True)

    for key, reason in PREVIEW_ONLY.items():
        if key in params:
            params.pop(key)
            output.skipped.append((key, reason))
    for key in sorted(params):
        output.skipped.append((key, "Parámetro sin correspondencia conocida en el nodo."))

    for key, property_name in CURVE_MAP.items():
        points = group.curves.get(key)
        if not points:
            continue
        for point in points:
            x = _num(group_name, f"curva {key}.x", point["x"])
            _num(group_name, f"curva {key}.y", point["y"], maximum=1.0)
            if x > 1.0:
                raise ExportError(f"[{group_name}] curva {key}: x debe estar en [0, 1].")
        if _curve_is_flat_one(points):
            output.skipped.append((f"curves.{key}", "Curva plana = 1.0 (valor por defecto)."))
            continue
        put(f"curves.{key}", property_name, ue.runtime_float_curve(points))

    invalid = [key for key in output.properties if key not in profile.node_properties]
    if invalid:
        raise ExportError(f"[{group_name}] propiedades inexistentes en {profile.plugin_version}: {invalid}")
    return output


def build_node_exports(project, profile: ExportProfile):
    if not project.groups:
        raise ExportError("El proyecto no tiene grupos de física para exportar.")
    seen = set()
    exports = []
    for group in project.groups:
        if group.name in seen:
            raise ExportError(f"Nombre de grupo duplicado: {group.name!r}")
        seen.add(group.name)
        exports.append(_build_group(group, profile, project))
    return exports
