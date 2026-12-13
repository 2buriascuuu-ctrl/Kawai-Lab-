"""Deterministic local Kawaii-Physics-inspired chain preview.

This module is intentionally documented as a preview.  It does not copy or
reproduce the Unreal plugin solver and must not be presented as exact parity.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math

import numpy as np


@dataclass
class SimulationState:
    positions: np.ndarray
    previous: np.ndarray

    def copy(self):
        return SimulationState(self.positions.copy(), self.previous.copy())


class FixedTimestepPreview:
    def __init__(self, fixed_dt=1.0 / 60.0, seed=0):
        if not 0 < fixed_dt <= 0.1:
            raise ValueError("fixed_dt debe estar entre 0 y 0.1 segundos.")
        self.fixed_dt = float(fixed_dt)
        self.seed = int(seed)
        self.reset_accumulator()

    def reset_accumulator(self):
        self.accumulator = 0.0

    def reset(self, rest_pose):
        rest = np.asarray(rest_pose, dtype=float)
        if rest.ndim != 2 or rest.shape[1] != 3 or len(rest) < 2:
            raise ValueError("Se requieren al menos dos puntos 3D.")
        if not np.isfinite(rest).all():
            raise ValueError("La pose inicial contiene valores no finitos.")
        rest = rest.copy()
        if np.any(np.linalg.norm(np.diff(rest, axis=0), axis=1) <= 1e-9):
            raise ValueError("La cadena contiene segmentos de longitud cero.")
        self.rest_pose = rest
        self.state = SimulationState(rest.copy(), rest.copy())
        self.reset_accumulator()
        return self.state.copy()

    @staticmethod
    def _expand(value, size, label):
        array = np.asarray(value, dtype=float)
        if array.ndim == 0:
            return np.full(size, float(array), dtype=float)
        array = array.reshape(-1)
        if len(array) != size:
            raise ValueError(f"{label} debe tener {size} valores o un único valor.")
        return array

    def step(self, damping=0.1, stiffness=0.05, gravity=(0.0, 0.0, -980.0),
             wind=(0.0, 0.0, 0.0), sphere_limits=None, iterations=8,
             target_pose=None):
        if not hasattr(self, "state"):
            raise RuntimeError("La simulación no tiene estado inicial.")
        rest = self.rest_pose
        pos = self.state.positions
        previous = self.state.previous
        size = len(pos)
        damping_values = np.clip(self._expand(damping, size, "damping"), 0.0, 1.0)
        stiffness_values = np.clip(self._expand(stiffness, size, "stiffness"), 0.0, 1.0)
        gravity = np.asarray(gravity, dtype=float).reshape(3)
        wind = np.asarray(wind, dtype=float).reshape(3)
        if not np.isfinite(gravity).all() or not np.isfinite(wind).all():
            raise ValueError("Gravedad y viento deben ser finitos.")

        rest_lengths = np.linalg.norm(np.diff(rest, axis=0), axis=1)
        old = pos.copy()
        velocity = pos - previous
        pos[1:] += velocity[1:] * (1.0 - damping_values[1:, None])
        pos[1:] += (gravity + wind) * self.fixed_dt * self.fixed_dt
        target = rest if target_pose is None else np.asarray(target_pose, dtype=float)
        if target.shape != pos.shape or not np.isfinite(target).all():
            raise ValueError("La pose objetivo debe tener la misma forma y ser finita.")
        pos[1:] += (target[1:] - pos[1:]) * stiffness_values[1:, None]

        for _ in range(max(1, int(iterations))):
            pos[0] = rest[0]
            for index, length in enumerate(rest_lengths):
                delta = pos[index + 1] - pos[index]
                distance = float(np.linalg.norm(delta))
                if distance > 1e-12:
                    pos[index + 1] -= delta * ((distance - length) / distance)
            for sphere in sphere_limits or []:
                if not bool(sphere.get("enabled", True)):
                    continue
                center = np.asarray(sphere.get("center", (0.0, 0.0, 0.0)), dtype=float)
                radius = float(sphere.get("radius", 0.0))
                if center.shape != (3,) or not np.isfinite(center).all() or radius < 0:
                    raise ValueError("El límite esférico tiene datos inválidos.")
                for index in range(1, size):
                    offset = pos[index] - center
                    distance = float(np.linalg.norm(offset))
                    if 1e-12 < distance < radius:
                        pos[index] = center + offset * (radius / distance)

        self.state.previous = old
        self.state.positions = pos
        return self.state.copy()

    def advance(self, elapsed, **kwargs):
        elapsed = max(0.0, float(elapsed))
        self.accumulator = min(self.accumulator + elapsed, 1.0)
        steps = 0
        state = self.state.copy()
        while self.accumulator + 1e-12 >= self.fixed_dt:
            state = self.step(**kwargs)
            self.accumulator -= self.fixed_dt
            steps += 1
        return state, steps

    def deterministic_digest(self):
        payload = np.ascontiguousarray(self.state.positions).tobytes()
        digest = hashlib.sha256(payload)
        digest.update(str(self.fixed_dt).encode("ascii"))
        digest.update(str(self.seed).encode("ascii"))
        return digest.hexdigest()


def collect_chain_bones(nodes, root_bone, exclude_bones=None, include_descendants=True):
    """Collect an actual hierarchy chain rooted at root_bone.

    Returns a deterministic depth-first bone path.  The function deliberately
    ignores generic scene nodes that are not marked as bones.
    """
    nodes = list(nodes or [])
    by_name = {str(node.get("name", "")): node for node in nodes}
    if root_bone not in by_name:
        raise KeyError(f"Root bone no existe en la jerarquía: {root_bone!r}")
    excluded = {str(name) for name in (exclude_bones or [])}
    children = {}
    for node in nodes:
        name = str(node.get("name", ""))
        parent = str(node.get("parent", ""))
        if name:
            children.setdefault(parent, []).append(name)

    chain = []
    visited = set()

    def visit(name):
        if name in visited or name in excluded:
            return
        visited.add(name)
        node = by_name[name]
        if node.get("kind") == "bone":
            chain.append(name)
        if include_descendants:
            for child in children.get(name, []):
                visit(child)

    visit(root_bone)
    if not chain:
        chain = [root_bone]
    return chain


def simulate_character_chain(nodes, reference_globals, rest_globals, chain_bones,
                             params=None, state=None, fixed_dt=1.0 / 60.0,
                             colliders=None):
    """Simulate a real imported bone chain over an animated reference pose.

    Returns `(final_globals, state)` with the exact precedence
    `rest/animation/reference -> physics chain positions -> skinning`.
    This is a generic deterministic preview, not a reproduction of the plugin.
    """
    if len(chain_bones) < 2:
        return dict(reference_globals), state
    params = dict(params or {})
    missing = [name for name in chain_bones if name not in reference_globals]
    if missing:
        raise KeyError(f"Faltan transformaciones de cadena: {missing[:8]}")

    rest_positions = np.asarray(
        [np.asarray(rest_globals[name], dtype=float)[:3, 3] for name in chain_bones],
        dtype=float,
    )
    reference_positions = np.asarray(
        [np.asarray(reference_globals[name], dtype=float)[:3, 3] for name in chain_bones],
        dtype=float,
    )
    if not np.isfinite(rest_positions).all() or not np.isfinite(reference_positions).all():
        raise ValueError("Las posiciones de la cadena contienen valores no finitos.")

    if state is None:
        preview = FixedTimestepPreview(fixed_dt=fixed_dt)
        preview.reset(reference_positions)
    else:
        preview = state
        preview.fixed_dt = float(fixed_dt)
        if not hasattr(preview, "state"):
            preview.reset(reference_positions)

    damping = float(params.get("damping", 0.1))
    stiffness = float(params.get("stiffness", 0.05))
    world_damping_location = float(params.get("world_damping_location", 0.8))
    sphere_limits = []
    for collider in colliders or []:
        if str(collider.get("kind", "spherical")).lower() != "spherical":
            continue
        driving = str(collider.get("driving_bone", ""))
        center = np.asarray(collider.get("offset_location", [0, 0, 0]), dtype=float)
        if driving and driving in reference_globals:
            center = np.asarray(reference_globals[driving], dtype=float)[:3, 3] + center
        sphere_limits.append({
            "enabled": bool(collider.get("enabled", True)),
            "center": center,
            "radius": float(collider.get("radius", 0.0)),
        })

    preview.rest_pose = rest_positions
    preview.fixed_dt = float(fixed_dt)
    preview.state.positions = 0.5 * preview.state.positions + 0.5 * reference_positions
    preview.step(
        damping=damping * (1.0 - world_damping_location * 0.25),
        stiffness=stiffness,
        gravity=(
            float(params.get("gravity_x", 0.0)),
            float(params.get("gravity_y", 0.0)),
            float(params.get("gravity_z", 0.0)),
        ),
        wind=(
            3.0 * float(params.get("wind_scale", 0.0))
            if params.get("wind_enabled", False) else 0.0,
            0.0,
            0.0,
        ),
        sphere_limits=sphere_limits,
        target_pose=reference_positions,
    )
    physical_positions = preview.state.positions

    by_name = {str(node.get("name", "")): node for node in nodes}
    final_globals = dict(reference_globals)
    final_globals.pop(None, None)
    parent_physical = {}
    for index, name in enumerate(chain_bones):
        final_matrix = np.asarray(reference_globals[name], dtype=float).copy()
        final_matrix[:3, 3] = physical_positions[index]
        final_globals[name] = final_matrix
        parent_physical[name] = str(by_name.get(name, {}).get("parent", ""))

    # Convert the physical world positions to proper local transforms so a
    # downstream call to compute_global_transforms does not double-apply world
    # physics positions.  This function is also the root of subsequent skinning.
    final_local = {}
    for index, name in enumerate(chain_bones):
        node_parent = parent_physical[name]
        parent_global = final_globals.get(
            node_parent,
            rest_globals.get(node_parent, np.eye(4)),
        )
        local = np.linalg.pinv(np.asarray(parent_global, dtype=float)) @ final_globals[name]
        final_local[name] = local
    return final_local, preview
