"""Simulador local de cadenas para previsualización; no replica el solver del plugin."""
import numpy as np


def evaluate_curve(points, x):
    """Interpolación lineal de una curva definida por puntos x/y normalizados."""
    if not points:
        return 1.0
    clean = sorted((float(p["x"]), float(p["y"])) for p in points)
    if len(clean) == 1:
        return clean[0][1]
    value = float(np.clip(x, clean[0][0], clean[-1][0]))
    for (x0, y0), (x1, y1) in zip(clean, clean[1:]):
        if x0 <= value <= x1:
            if abs(x1 - x0) < 1e-12:
                return y1
            alpha = (value - x0) / (x1 - x0)
            return y0 + (y1 - y0) * alpha
    return clean[-1][1]


def simulate_chain(points, damping=0.15, stiffness=0.08, gravity=(0, 0, -9.81),
                   dt=1/60, steps=4, iterations=8, wind=(0, 0, 0),
                   planar_constraint="Disabled", sphere_limits=None):
    """Simula una cadena de puntos con anclaje, longitud y colisiones esféricas.

    Es una vista previa genérica para probar tendencias. No pretende reproducir
    los resultados del nodo Kawaii Physics de Unreal Engine.
    """
    rest_pose = np.asarray(points, dtype=float).copy()
    if rest_pose.ndim != 2 or rest_pose.shape[1] != 3 or len(rest_pose) < 2:
        raise ValueError("Se requieren al menos dos puntos 3D.")
    if not np.isfinite(rest_pose).all():
        raise ValueError("Los puntos contienen valores no finitos.")
    rest = np.linalg.norm(np.diff(rest_pose, axis=0), axis=1)
    if np.any(rest < 1e-9):
        raise ValueError("La cadena contiene segmentos de longitud cero.")
    dt = float(dt)
    if not 0 < dt <= 0.1:
        raise ValueError("El intervalo dt debe estar entre 0 y 0.1 segundos.")

    pos = rest_pose.copy()
    previous = pos.copy()
    anchor = pos[0].copy()
    gravity = np.asarray(gravity, dtype=float).reshape(3)
    wind = np.asarray(wind, dtype=float).reshape(3)
    def expand_parameter(value, label):
        values = np.asarray(value, dtype=float)
        if values.ndim == 0:
            return np.full(len(pos), float(values), dtype=float)
        values = values.reshape(-1)
        if len(values) == len(pos) - 1:
            values = np.concatenate(([values[0]], values))
        if len(values) != len(pos):
            raise ValueError(f"{label} debe ser un valor o tener un valor por punto/segmento.")
        return values

    damping_values = np.clip(expand_parameter(damping, "Damping"), 0.0, 1.0)
    stiffness_values = np.clip(expand_parameter(stiffness, "Stiffness"), 0.0, 1.0)
    spheres = sphere_limits or []

    axis_map = {"X": 0, "Y": 1, "Z": 2}
    frozen_axis = axis_map.get(str(planar_constraint).upper())
    for _ in range(max(1, int(steps))):
        old = pos.copy()
        velocity = pos - previous
        pos[1:] += velocity[1:] * (1.0 - damping_values[1:, None]) + (gravity + wind) * dt * dt
        pos[1:] += (rest_pose[1:] - pos[1:]) * stiffness_values[1:, None]
        if frozen_axis is not None:
            pos[1:, frozen_axis] = rest_pose[1:, frozen_axis]

        for _ in range(max(1, int(iterations))):
            pos[0] = anchor
            for idx, length in enumerate(rest):
                delta = pos[idx + 1] - pos[idx]
                distance = float(np.linalg.norm(delta))
                if distance > 1e-12:
                    correction = delta * ((distance - length) / distance)
                    # El primer punto es fijo; todo el ajuste va al extremo móvil.
                    pos[idx + 1] -= correction
            for sphere in spheres:
                center = np.asarray(sphere.get("center", (0, 0, 0)), dtype=float)
                radius = max(0.0, float(sphere.get("radius", 0.0)))
                for idx in range(1, len(pos)):
                    delta = pos[idx] - center
                    distance = float(np.linalg.norm(delta))
                    if 1e-12 < distance < radius:
                        pos[idx] = center + delta * (radius / distance)
            if frozen_axis is not None:
                pos[1:, frozen_axis] = rest_pose[1:, frozen_axis]
        previous = old
        pos[0] = anchor
    return pos
