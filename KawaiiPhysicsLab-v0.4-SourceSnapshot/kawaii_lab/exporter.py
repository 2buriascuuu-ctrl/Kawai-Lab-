"""Exportación de perfiles y guía de transferencia manual a Kawaii Physics."""
import json
from pathlib import Path

CURVE_MAP = {
    "damping": "DampingCurveData",
    "stiffness": "StiffnessCurveData",
    "world_damping_location": "WorldDampingLocationCurveData",
    "world_damping_rotation": "WorldDampingRotationCurveData",
    "collision_radius": "RadiusCurveData",
    "limit_angle": "LimitAngleCurveData",
}

PARAMETER_MAP = {
    "damping": "Damping",
    "stiffness": "Stiffness",
    "world_damping_location": "WorldDampingLocation",
    "world_damping_rotation": "WorldDampingRotation",
    "collision_radius": "CollisionRadius",
    "limit_angle": "LimitAngle",
    "target_frame_rate": "TargetFrameRate",
    "warm_up_frames": "WarmUpFrames",
    "teleport_distance_threshold": "TeleportDistanceThreshold",
    "teleport_rotation_threshold": "TeleportRotationThreshold",
    "dummy_bone_length": "DummyBoneLength",
    "bone_forward_axis": "BoneForwardAxis",
    "update_physics_settings_in_game": "bUpdatePhysicsSettingsInGame",
    "reset_bone_transform_when_bone_not_found": "bResetBoneTransformWhenBoneNotFound",
    "planar_constraint": "PlanarConstraint",
    "wind_enabled": "bEnableWind",
    "wind_scale": "WindScale",
}


def export_universal(project, path):
    groups = []
    for group in project.groups:
        preview_only_keys = {"gravity_scale"}
        gravity_keys = {"gravity_x", "gravity_y", "gravity_z"}
        mapped = {PARAMETER_MAP.get(key, key): value for key, value in group.params.items()
                  if key not in preview_only_keys | gravity_keys}
        mapped["Gravity"] = {axis.upper(): group.params.get(f"gravity_{axis}", 0.0)
                             for axis in ("x", "y", "z")}
        preview_only = {key: value for key, value in group.params.items() if key in preview_only_keys}
        mapped_curves = {CURVE_MAP.get(key, key): points for key, points in group.curves.items()}
        groups.append({
            "Name": group.name,
            "RootBone": group.root_bone,
            "ExcludeBones": list(group.exclude_bones),
            "BonesSelectedForReference": list(group.bones),
            "Parameters": mapped,
            "CurveData": mapped_curves,
            "PreviewOnly": preview_only,
            "Notes": group.notes,
        })
    payload = {
        "format": "KawaiiPhysicsLab.UniversalProfile",
        "format_version": 2,
        "notice": (
            "Perfil auxiliar para transferir valores al nodo KawaiiPhysics. "
            "No es un asset nativo de Unreal ni configura automáticamente un Animation Blueprint."
        ),
        "target": {"engine": "Unreal Engine 4.27", "plugin_version": "Kawaii Physics 1.11.1"},
        "project": {"name": project.name, "model_path": project.model_path,
                    "project_id": project.project_id},
        "groups": groups,
    }
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def export_report(project, path):
    lines = [f"# Informe de físicas — {project.name}", "",
             f"Modelo: {project.model_path or 'No asignado'}", "",
             "> Perfil de apoyo para transferir datos al nodo KawaiiPhysics 1.11.1 en UE4.27.",
             "> No genera un Animation Blueprint ni un asset nativo de Unreal.", ""]
    for group in project.groups:
        lines += [f"## {group.name}", f"- Root Bone: `{group.root_bone or 'No asignado'}`",
                  f"- Exclude Bones: {', '.join(group.exclude_bones) or 'Ninguno'}",
                  f"- Huesos de referencia: {', '.join(group.bones) or 'No asignados'}", "",
                  "### Parámetros", "| Campo de Kawaii Physics | Valor |", "|---|---:|"]
        preview_only_keys = {"gravity_scale"}
        gravity_keys = {"gravity_x", "gravity_y", "gravity_z"}
        for key, value in group.params.items():
            if key not in preview_only_keys | gravity_keys:
                lines.append(f"| {PARAMETER_MAP.get(key, key)} | {value} |")
        gravity = ", ".join(f"{axis.upper()}={group.params.get('gravity_' + axis, 0.0)}"
                             for axis in ("x", "y", "z"))
        lines.append(f"| Gravity | ({gravity}) |")
        lines += ["", "### Ajustes de previsualización (no son campos del nodo)",
                  "| Ajuste local | Valor |", "|---|---:|"]
        for key in sorted(preview_only_keys):
            lines.append(f"| {key} | {group.params.get(key)} |")
        lines += ["", "### Curvas", "| Curva | Puntos (posición:valor) |", "|---|---|"]
        for key, points in group.curves.items():
            values = ", ".join(f"{float(p['x']):.3f}:{float(p['y']):.3f}" for p in points)
            lines.append(f"| {CURVE_MAP.get(key, key)} | {values} |")
        if group.notes:
            lines += ["", "### Notas", group.notes]
        lines.append("")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines), encoding="utf-8")
    return target
