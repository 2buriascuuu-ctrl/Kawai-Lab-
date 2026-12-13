"""Format Unreal property values accepted by set_graph_node_property_from_string."""
from __future__ import annotations

import math


def fmt_float(value) -> str:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"Valor no finito: {value}")
    return "%.9g" % value


def fmt_bool(value) -> str:
    return "True" if value else "False"


def fmt_int(value) -> str:
    return str(int(value))


def fmt_vector(value) -> str:
    values = [float(value) for value in value]
    if len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise ValueError("Un FVector debe tener tres componentes finitas.")
    return "(X={:.9g},Y={:.9g},Z={:.9g})".format(*values)


def fmt_rotator(value) -> str:
    values = [float(value) for value in value]
    if len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise ValueError("Un FRotator debe tener tres componentes finitas.")
    return "(Pitch={:.9g},Yaw={:.9g},Roll={:.9g})".format(*values)


def quote_bone_name(name: str) -> str:
    name = str(name)
    if not name.strip():
        raise ValueError("El nombre de un hueso no puede estar vacío.")
    if any(ord(character) < 32 for character in name):
        raise ValueError(f"El nombre de hueso contiene caracteres de control: {name!r}")
    return '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'


def bone_ref(name: str) -> str:
    return f"(BoneName={quote_bone_name(name)})"


def bone_ref_array(names) -> str:
    return "(" + ",".join(bone_ref(name) for name in names) + ")"


def struct(fields) -> str:
    return "(" + ",".join(f"{name}={value}" for name, value in fields) + ")"


def runtime_float_curve(points) -> str:
    """FRuntimeFloatCurve with linear interpolation."""
    values = sorted((float(point["x"]), float(point["y"])) for point in points)
    keys = ",".join(
        f"(InterpMode=RCIM_Linear,Time={fmt_float(x)},Value={fmt_float(y)})"
        for x, y in values
    )
    return f"(EditorCurveData=(Keys=({keys})),ExternalCurve=None)"
