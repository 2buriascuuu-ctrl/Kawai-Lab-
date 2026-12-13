"""CPU linear-blend skinning core. Independent from the Qt/OpenGL UI."""
from __future__ import annotations

from dataclasses import dataclass, field
import math

import numpy as np


def euler_to_matrix(euler_degrees) -> np.ndarray:
    values = np.asarray(tuple(euler_degrees), dtype=float)
    if values.shape != (3,) or not np.isfinite(values).all():
        raise ValueError("Se requieren tres ángulos Euler finitos.")
    rx, ry, rz = np.deg2rad(values)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    mx = np.array([[1, 0, 0, 0], [0, cx, -sx, 0], [0, sx, cx, 0], [0, 0, 0, 1]], float)
    my = np.array([[cy, 0, sy, 0], [0, 1, 0, 0], [-sy, 0, cy, 0], [0, 0, 0, 1]], float)
    mz = np.array([[cz, -sz, 0, 0], [sz, cz, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float)
    return mz @ my @ mx


def _matrix4(value, label):
    matrix = np.asarray(value, dtype=float)
    if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
        raise ValueError(f"{label} debe ser una matriz 4x4 finita.")
    return matrix


def compute_global_transforms(nodes, rotation_overrides=None, local_overrides=None):
    """Resolve node transforms using column vectors: world = parent_world @ local.

    rotation_overrides are post-multiplied Euler rotations in degrees. local_overrides
    replace the complete local matrix and are intended for future animation/physics.
    """
    rotation_overrides = rotation_overrides or {}
    local_overrides = local_overrides or {}
    by_name = {}
    for node in nodes:
        name = str(node.get("name", ""))
        if not name:
            continue
        if name in by_name:
            raise ValueError(f"Nombre de nodo duplicado: {name!r}")
        by_name[name] = node

    result: dict[str, np.ndarray] = {}

    def resolve(name, stack):
        if name in result:
            return result[name]
        if name in stack:
            raise ValueError(f"Ciclo en la jerarquía en {name!r}")
        node = by_name[name]
        if name in local_overrides:
            local = _matrix4(local_overrides[name], f"Transformación local de {name}")
        else:
            local = _matrix4(node.get("local_transform", np.eye(4)), f"Transformación local de {name}")
        if name in rotation_overrides:
            local = local @ euler_to_matrix(rotation_overrides[name])
        parent = str(node.get("parent", ""))
        if parent and parent in by_name:
            stack.add(name)
            parent_world = resolve(parent, stack)
            stack.remove(name)
        else:
            parent_world = np.eye(4)
        result[name] = parent_world @ local
        return result[name]

    for name in by_name:
        resolve(name, set())
    return result


@dataclass
class SkinnedMesh:
    """Dense per-vertex influences; unused influence slots have weight zero."""
    name: str
    rest_vertices: np.ndarray
    faces: np.ndarray
    bone_names: list
    offsets: np.ndarray
    joint_indices: np.ndarray
    joint_weights: np.ndarray
    rest_normals: np.ndarray | None = None
    mesh_world: np.ndarray = field(default_factory=lambda: np.eye(4))
    source_mesh_index: int | None = None

    @property
    def unweighted_vertices(self) -> np.ndarray:
        return np.flatnonzero(self.joint_weights.sum(axis=1) <= 1e-12)


def build_skinned_mesh(
    name, vertices, faces, bones, normals=None, mesh_world=None, source_mesh_index=None
):
    """Build from (bone_name, offset_4x4, vertex_ids, weights) tuples.

    No influence is truncated. Per-vertex weights are normalized; vertices without
    influences remain unchanged when skinned.
    """
    vertices = np.asarray(vertices, dtype=float).reshape(-1, 3)
    if not np.isfinite(vertices).all():
        raise ValueError("La malla contiene vértices no finitos.")
    n = len(vertices)
    faces = np.asarray(faces, dtype=np.int64).reshape(-1, 3)
    if faces.size and (faces.min() < 0 or faces.max() >= n):
        raise ValueError("La malla contiene índices de cara fuera del rango de vértices.")

    bones = list(bones)
    names = [str(b[0]) for b in bones]
    if any(not name.strip() for name in names):
        raise ValueError("Los nombres de huesos no pueden estar vacíos.")
    if len(names) != len(set(names)):
        raise ValueError("Hay nombres de huesos duplicados en la malla.")

    offsets_list = [_matrix4(b[1], f"Offset de {names[i]}") for i, b in enumerate(bones)]
    offsets = np.stack(offsets_list) if offsets_list else np.zeros((0, 4, 4), dtype=float)
    per_vertex: list[list] = [[] for _ in range(n)]
    for bi, (_, _, ids, weights) in enumerate(bones):
        ids = np.asarray(ids).reshape(-1)
        weights = np.asarray(weights, dtype=float).reshape(-1)
        if len(ids) != len(weights):
            raise ValueError(f"El hueso {names[bi]!r} tiene distinto número de índices y pesos.")
        for vertex_id, weight in zip(ids, weights):
            vid = int(vertex_id)
            if not 0 <= vid < n:
                raise ValueError(f"Índice de vértice fuera de rango en {names[bi]!r}: {vid}")
            if not np.isfinite(weight) or weight < 0:
                raise ValueError(f"Peso inválido en {names[bi]!r}: {weight}")
            if weight > 0:
                per_vertex[vid].append((bi, float(weight)))

    k = max(1, max((len(influences) for influences in per_vertex), default=1))
    joint_indices = np.zeros((n, k), dtype=np.int32)
    joint_weights = np.zeros((n, k), dtype=float)
    for vertex_id, influences in enumerate(per_vertex):
        for slot, (bone_index, weight) in enumerate(influences):
            joint_indices[vertex_id, slot] = bone_index
            joint_weights[vertex_id, slot] = weight
    sums = joint_weights.sum(axis=1, keepdims=True)
    joint_weights = np.divide(joint_weights, sums, out=np.zeros_like(joint_weights), where=sums > 1e-12)

    if normals is None:
        rest_normals = None
    else:
        rest_normals = np.asarray(normals, dtype=float).reshape(-1, 3)
        if len(rest_normals) != n or not np.isfinite(rest_normals).all():
            raise ValueError("Las normales deben ser finitas y tener un elemento por vértice.")
    world = np.eye(4) if mesh_world is None else _matrix4(mesh_world, "Transformación global de la malla")

    return SkinnedMesh(
        name=str(name), rest_vertices=vertices, faces=faces, bone_names=names,
        offsets=offsets, joint_indices=joint_indices, joint_weights=joint_weights,
        rest_normals=rest_normals, mesh_world=world,
        source_mesh_index=source_mesh_index,
    )


def skin_matrices(mesh: SkinnedMesh, globals_by_name) -> np.ndarray:
    """Return global(bone) @ Assimp offset matrices. Missing bones raise KeyError."""
    out = np.empty_like(mesh.offsets)
    for index, name in enumerate(mesh.bone_names):
        if name not in globals_by_name:
            raise KeyError(f"El hueso {name!r} no existe en la jerarquía.")
        out[index] = _matrix4(globals_by_name[name], f"Transformación global de {name}") @ mesh.offsets[index]
    return out


def skin_vertices(mesh: SkinnedMesh, globals_by_name) -> np.ndarray:
    """Return deformed positions; unweighted vertices remain at rest."""
    if not mesh.bone_names:
        return mesh.rest_vertices.copy()
    return _blend_positions(mesh, skin_matrices(mesh, globals_by_name))


def skin_normals(mesh: SkinnedMesh, globals_by_name) -> np.ndarray:
    """Transform normals with the inverse-transpose of each blended linear transform."""
    if mesh.rest_normals is None:
        raise ValueError("La malla no tiene normales.")
    if not mesh.bone_names:
        return mesh.rest_normals.copy()

    matrices = skin_matrices(mesh, globals_by_name)
    count = len(mesh.rest_vertices)
    blended = np.zeros((count, 3, 3), dtype=float)
    for slot in range(mesh.joint_indices.shape[1]):
        per_vertex = matrices[mesh.joint_indices[:, slot], :3, :3]
        blended += mesh.joint_weights[:, slot, None, None] * per_vertex

    output = mesh.rest_normals.copy()
    weighted = mesh.joint_weights.sum(axis=1) > 1e-12
    for index in np.flatnonzero(weighted):
        try:
            normal_matrix = np.linalg.inv(blended[index]).T
        except np.linalg.LinAlgError:
            normal_matrix = np.linalg.pinv(blended[index]).T
        output[index] = normal_matrix @ mesh.rest_normals[index]
    lengths = np.linalg.norm(output, axis=1, keepdims=True)
    return np.divide(output, lengths, out=mesh.rest_normals.copy(), where=lengths > 1e-12)


def _blend_positions(mesh, matrices):
    output = np.zeros_like(mesh.rest_vertices)
    for slot in range(mesh.joint_indices.shape[1]):
        per_vertex = matrices[mesh.joint_indices[:, slot]]
        moved = np.einsum("nij,nj->ni", per_vertex[:, :3, :3], mesh.rest_vertices)
        moved += per_vertex[:, :3, 3]
        output += mesh.joint_weights[:, slot, None] * moved
    unweighted = mesh.joint_weights.sum(axis=1) <= 1e-12
    output[unweighted] = mesh.rest_vertices[unweighted]
    return output
