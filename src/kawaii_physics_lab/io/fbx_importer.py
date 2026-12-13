"""FBX scene import adapter backed by the pinned assimp-py binding."""
from __future__ import annotations

from pathlib import Path
from typing import Any
import importlib

import numpy as np

from kawaii_physics_lab.core.animation import AnimationClip
from kawaii_physics_lab.scene import BoneData, ImportedScene, MaterialData, MeshData, NodeData


class FBXImportError(RuntimeError):
    """Raised when an FBX cannot be imported without silently losing scene data."""


def _buffer(value: Any, dtype: Any, shape: tuple[int, ...] | None = None) -> np.ndarray:
    if value is None:
        return np.empty((0,), dtype=dtype)
    try:
        result = np.frombuffer(value, dtype=dtype).copy()
    except (TypeError, BufferError):
        result = np.asarray(value, dtype=dtype).copy()
    if shape is not None:
        if result.size % int(np.prod(shape[1:])) != 0:
            raise ValueError(f"Buffer length {result.size} is incompatible with shape {shape}.")
        result = result.reshape(shape)
    return result


def _optional_vectors(value: Any, count: int, width: int, label: str) -> np.ndarray | None:
    if value is None or len(value) == 0:
        return None
    data = _buffer(value, np.float32)
    if data.size != count * width:
        raise ValueError(f"{label} has {data.size} values; expected {count * width}.")
    return data.reshape(count, width)


def _node(node: Any) -> NodeData:
    matrix = np.asarray(node.transformation, dtype=np.float64)
    return NodeData(
        str(node.name),
        matrix,
        tuple(int(index) for index in (node.mesh_indices or ())),
        tuple(_node(child) for child in (node.children or ())),
    )


def _all_node_names(root: NodeData) -> dict[str, int]:
    counts: dict[str, int] = {}
    def walk(node: NodeData) -> None:
        counts[node.name] = counts.get(node.name, 0) + 1
        for child in node.children:
            walk(child)
    walk(root)
    return counts


def _material(raw: Any, index: int) -> MaterialData:
    props = dict(raw or {})
    name = str(props.pop("NAME", f"Material_{index}"))
    textures: dict[str, tuple[str, ...]] = {}
    raw_textures = props.pop("TEXTURES", {}) or {}
    if isinstance(raw_textures, dict):
        for texture_type, values in raw_textures.items():
            if isinstance(values, (str, bytes)):
                values = (values,)
            textures[str(texture_type)] = tuple(str(value) for value in (values or ()))
    return MaterialData(name, props, textures)


def _animation(raw: Any, source_path: str) -> tuple[AnimationClip, str | None]:
    ticks = float(getattr(raw, "ticks_per_second", 0.0) or 0.0)
    if ticks > 0:
        return AnimationClip.from_assimp(raw, source_path), None
    # assimp-py documents zero ticks_per_second as unspecified and duration as seconds.
    # Use a 1 Hz neutral time base; do not claim the file provided an FPS value.
    proxy = type("AnimationSecondsProxy", (), {})()
    proxy.name = raw.name
    proxy.duration = raw.duration
    proxy.ticks_per_second = 1.0
    proxy.channels = raw.channels
    clip = AnimationClip.from_assimp(proxy, source_path)
    return clip, f"Animation {clip.name!r} has unspecified ticks_per_second; duration treated as seconds."


def import_fbx(path: str | Path) -> ImportedScene:
    """Import FBX mesh, hierarchy, skinning, materials and animation records."""
    source = Path(path).expanduser()
    if not source.is_file():
        raise FBXImportError(f"FBX file does not exist: {source}")
    if source.suffix.casefold() != ".fbx":
        raise FBXImportError(f"Expected an .fbx file, received: {source.name}")
    try:
        assimp = importlib.import_module("assimp_py")
        flags = (
            assimp.Process_Triangulate
            | assimp.Process_ValidateDataStructure
            | assimp.Process_PopulateArmatureData
        )
        raw_scene = assimp.import_file(str(source), flags)
        if raw_scene is None or raw_scene.root_node is None:
            raise ValueError("Assimp returned an empty scene or missing root node.")
        root = _node(raw_scene.root_node)
        node_names = _all_node_names(root)
        meshes: list[MeshData] = []
        for mesh_index, raw_mesh in enumerate(raw_scene.meshes):
            vertices = _buffer(raw_mesh.vertices, np.float32).reshape(-1, 3)
            indices = _buffer(raw_mesh.indices, np.uint32)
            if indices.size % 3:
                raise ValueError(f"Mesh {mesh_index} indices are not triangulated.")
            faces = indices.reshape(-1, 3)
            bones: list[BoneData] = []
            for raw_bone in (raw_mesh.bones or ()):
                ids = _buffer(raw_bone.weight_vertex_ids, np.uint32)
                weights = _buffer(raw_bone.weights, np.float32)
                node_name = raw_bone.node_name or None
                if node_name is None and node_names.get(str(raw_bone.name)) == 1:
                    node_name = str(raw_bone.name)
                if node_name is not None and node_names.get(str(node_name), 0) != 1:
                    raise ValueError(
                        f"Bone {raw_bone.name!r} resolves to ambiguous or missing node {node_name!r}."
                    )
                bones.append(BoneData(
                    str(raw_bone.name), node_name, raw_bone.armature_name or None,
                    raw_bone.offset_matrix, ids, weights,
                ))
            count = len(vertices)
            texcoords = tuple(
                _buffer(channel, np.float32).reshape(count, -1)
                for channel in (raw_mesh.texcoords or ())
                if channel is not None and len(channel)
            )
            colors = tuple(
                _buffer(channel, np.float32).reshape(count, -1)
                for channel in (raw_mesh.colors or ())
                if channel is not None and len(channel)
            )
            meshes.append(MeshData(
                str(raw_mesh.name or f"Mesh_{mesh_index}"), vertices, faces,
                int(raw_mesh.material_index),
                _optional_vectors(raw_mesh.normals, count, 3, "Normals"),
                _optional_vectors(raw_mesh.tangents, count, 3, "Tangents"),
                _optional_vectors(raw_mesh.bitangents, count, 3, "Bitangents"),
                texcoords, colors, tuple(bones),
            ))
        if not meshes:
            raise ValueError("FBX contains no mesh geometry.")
        materials = tuple(
            _material(material, index)
            for index, material in enumerate(raw_scene.materials or ())
        ) or (MaterialData("DefaultMaterial"),)
        animations: list[AnimationClip] = []
        warnings: list[str] = []
        for raw_animation in (raw_scene.animations or ()):
            clip, warning = _animation(raw_animation, str(source))
            animations.append(clip)
            if warning:
                warnings.append(warning)
        return ImportedScene(
            str(source), root, tuple(meshes), materials, tuple(animations),
            "Assimp", str(getattr(assimp, "__version__", "unknown")), tuple(warnings),
        )
    except FBXImportError:
        raise
    except Exception as exc:
        raise FBXImportError(f"Could not import FBX {source.name}: {exc}") from exc
