"""Load complete skinning data (weights and Assimp offset matrices) using assimp_py."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from kawaii_lab.skinning import build_skinned_mesh


def _read_buffer(value, dtype, description, *, optional=False):
    if value is None:
        if optional:
            return None
        raise ValueError(f"Assimp no proporcionó datos para {description}.")
    try:
        return np.frombuffer(value, dtype=dtype)
    except (TypeError, ValueError, BufferError) as exc:
        raise ValueError(f"Datos inválidos para {description}: {exc}") from exc


def load_skinned_meshes(path):
    """Return (SkinnedMesh list, hierarchy nodes).

    Supports FBX, GLB and glTF. Only meshes that actually contain bones are returned.
    """
    import assimp_py

    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"No existe el archivo: {source}")
    flags = (
        assimp_py.Process_Triangulate
        | assimp_py.Process_ValidateDataStructure
        | assimp_py.Process_PopulateArmatureData
    )
    scene = assimp_py.import_file(str(source), flags)
    if scene is None:
        raise ValueError("Assimp no pudo importar el archivo.")

    nodes = []
    mesh_world = {}

    def visit(node, parent_name, parent_world):
        name = str(node.name)
        local = np.asarray(node.transformation, dtype=float)
        if local.shape != (4, 4) or not np.isfinite(local).all():
            raise ValueError(f"Transformación inválida en el nodo {name!r}.")
        world = parent_world @ local
        nodes.append({"name": name, "parent": parent_name, "local_transform": local.tolist()})
        for mesh_index in list(node.mesh_indices or []):
            mesh_world.setdefault(int(mesh_index), world.copy())
        for child in list(node.children or []):
            visit(child, name, world)

    visit(scene.root_node, "", np.eye(4))

    result = []
    for mesh_index, mesh in enumerate(scene.meshes):
        bones = list(getattr(mesh, "bones", []) or [])
        if not bones:
            continue
        name = str(mesh.name or f"Mesh_{mesh_index}")
        vertex_data = _read_buffer(
            getattr(mesh, "vertices", None), np.float32, f"vértices de {name}"
        )
        index_data = _read_buffer(
            getattr(mesh, "indices", None), np.uint32, f"índices de {name}"
        )
        if vertex_data.size % 3:
            raise ValueError(f"La malla {name!r} tiene un buffer de vértices incompleto.")
        if index_data.size % 3:
            raise ValueError(f"La malla {name!r} tiene índices que no forman triángulos.")
        vertices = vertex_data.reshape(-1, 3).astype(float)
        faces = index_data.reshape(-1, 3).astype(np.int64)
        normals = None
        normal_data = _read_buffer(
            getattr(mesh, "normals", None), np.float32,
            f"normales de {name}", optional=True,
        )
        if normal_data is not None and normal_data.size:
            if normal_data.size % 3:
                raise ValueError(f"La malla {name!r} tiene un buffer de normales incompleto.")
            normals = normal_data.reshape(-1, 3).astype(float)
        bone_data = []
        for bone in bones:
            weight_count = int(getattr(bone, "num_weights", 0) or 0)
            vertex_ids = _read_buffer(
                getattr(bone, "weight_vertex_ids", None), np.uint32,
                f"índices de pesos de {bone.name}", optional=weight_count == 0,
            )
            weights = _read_buffer(
                getattr(bone, "weights", None), np.float32,
                f"pesos de {bone.name}", optional=weight_count == 0,
            )
            if vertex_ids is None:
                vertex_ids = np.empty(0, dtype=np.uint32)
            if weights is None:
                weights = np.empty(0, dtype=np.float32)
            bone_name = str(bone.node_name or bone.name)
            bone_data.append((bone_name, np.asarray(bone.offset_matrix, dtype=float), vertex_ids, weights))
        result.append(
            build_skinned_mesh(
                name,
                vertices,
                faces,
                bone_data,
                normals=normals,
                mesh_world=mesh_world.get(mesh_index),
                source_mesh_index=mesh_index,
            )
        )
    return result, nodes
