"""Validated, immutable records for imported 3D scenes.

Matrices are stored as Assimp's 4x4 row-major numeric layout without implicit
axis, unit, handedness, or mesh-space conversion. Geometry remains mesh-local.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import numpy as np


def _array(value: Any, dtype: Any, shape_tail: tuple[int, ...], label: str) -> np.ndarray:
    result = np.array(value, dtype=dtype, copy=True, order="C")
    if result.ndim != len(shape_tail) + 1 or result.shape[1:] != shape_tail:
        raise ValueError(f"{label} must have shape (N, {', '.join(map(str, shape_tail))}).")
    if not np.isfinite(result).all():
        raise ValueError(f"{label} must contain only finite values.")
    result.setflags(write=False)
    return result


def _matrix(value: Any, label: str) -> np.ndarray:
    result = np.array(value, dtype=np.float64, copy=True, order="C")
    if result.shape != (4, 4) or not np.isfinite(result).all():
        raise ValueError(f"{label} must be a finite 4x4 matrix.")
    result.setflags(write=False)
    return result


@dataclass(frozen=True)
class NodeData:
    name: str
    transform: np.ndarray
    mesh_indices: tuple[int, ...] = ()
    children: tuple["NodeData", ...] = ()

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Node name cannot be empty.")
        object.__setattr__(self, "transform", _matrix(self.transform, "Node transform"))
        indices = tuple(int(i) for i in self.mesh_indices)
        if any(i < 0 for i in indices):
            raise ValueError("Node mesh indices cannot be negative.")
        object.__setattr__(self, "mesh_indices", indices)
        object.__setattr__(self, "children", tuple(self.children))


@dataclass(frozen=True)
class BoneData:
    name: str
    node_name: str | None
    armature_name: str | None
    offset_matrix: np.ndarray
    vertex_ids: np.ndarray
    weights: np.ndarray

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Bone name cannot be empty.")
        object.__setattr__(self, "offset_matrix", _matrix(self.offset_matrix, "Bone offset matrix"))
        ids = np.array(self.vertex_ids, dtype=np.uint32, copy=True, order="C").reshape(-1)
        weights = np.array(self.weights, dtype=np.float32, copy=True, order="C").reshape(-1)
        if len(ids) != len(weights):
            raise ValueError("Bone vertex IDs and weights must have equal lengths.")
        if not np.isfinite(weights).all() or np.any(weights < 0):
            raise ValueError("Bone weights must be finite and non-negative.")
        ids.setflags(write=False)
        weights.setflags(write=False)
        object.__setattr__(self, "vertex_ids", ids)
        object.__setattr__(self, "weights", weights)


@dataclass(frozen=True)
class MeshData:
    name: str
    vertices: np.ndarray
    faces: np.ndarray
    material_index: int
    normals: np.ndarray | None = None
    tangents: np.ndarray | None = None
    bitangents: np.ndarray | None = None
    texcoords: tuple[np.ndarray, ...] = ()
    colors: tuple[np.ndarray, ...] = ()
    bones: tuple[BoneData, ...] = ()

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Mesh name cannot be empty.")
        vertices = _array(self.vertices, np.float32, (3,), "Mesh vertices")
        faces = np.array(self.faces, dtype=np.uint32, copy=True, order="C")
        if faces.ndim != 2 or faces.shape[1] != 3:
            raise ValueError("Mesh faces must be triangulated with shape (N, 3).")
        if faces.size and int(faces.max()) >= len(vertices):
            raise ValueError("Mesh face index references a missing vertex.")
        if self.material_index < 0:
            raise ValueError("Mesh material index cannot be negative.")
        object.__setattr__(self, "vertices", vertices)
        faces.setflags(write=False)
        object.__setattr__(self, "faces", faces)
        for field_name in ("normals", "tangents", "bitangents"):
            value = getattr(self, field_name)
            if value is not None:
                arr = _array(value, np.float32, (3,), f"Mesh {field_name}")
                if len(arr) != len(vertices):
                    raise ValueError(f"Mesh {field_name} count must match vertex count.")
                object.__setattr__(self, field_name, arr)
        for field_name in ("texcoords", "colors"):
            channels = tuple(
                _array(channel, np.float32, (channel.shape[1],), f"Mesh {field_name}")
                for channel in getattr(self, field_name)
            )
            if any(len(channel) != len(vertices) for channel in channels):
                raise ValueError(f"Mesh {field_name} counts must match vertex count.")
            object.__setattr__(self, field_name, channels)
        bones = tuple(self.bones)
        for bone in bones:
            if bone.vertex_ids.size and int(bone.vertex_ids.max()) >= len(vertices):
                raise ValueError(f"Bone {bone.name!r} references a missing mesh vertex.")
        object.__setattr__(self, "bones", bones)


@dataclass(frozen=True)
class MaterialData:
    name: str
    properties: Mapping[str, Any] = field(default_factory=dict)
    texture_refs: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "properties", dict(self.properties))
        object.__setattr__(
            self, "texture_refs",
            {str(key): tuple(str(item) for item in value) for key, value in self.texture_refs.items()},
        )


@dataclass(frozen=True)
class ImportedScene:
    source_path: str
    root_node: NodeData
    meshes: tuple[MeshData, ...]
    materials: tuple[MaterialData, ...]
    animations: tuple[Any, ...]
    importer_name: str
    importer_version: str
    warnings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        meshes = tuple(self.meshes)
        materials = tuple(self.materials)
        if not meshes:
            raise ValueError("Imported scene must contain at least one mesh.")
        if not materials:
            raise ValueError("Imported scene must contain at least one material record.")
        def validate(node: NodeData) -> None:
            if any(index >= len(meshes) for index in node.mesh_indices):
                raise ValueError(f"Node {node.name!r} references a missing mesh.")
            for child in node.children:
                validate(child)
        validate(self.root_node)
        for mesh in meshes:
            if mesh.material_index >= len(materials):
                raise ValueError(f"Mesh {mesh.name!r} references a missing material.")
        object.__setattr__(self, "meshes", meshes)
        object.__setattr__(self, "materials", materials)
        object.__setattr__(self, "animations", tuple(self.animations))
        object.__setattr__(self, "warnings", tuple(self.warnings))
        object.__setattr__(self, "source_path", str(Path(self.source_path)))
