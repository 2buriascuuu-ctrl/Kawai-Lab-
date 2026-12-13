"""Importación de escenas 3D y metadatos de esqueleto/skinning."""
from __future__ import annotations

from pathlib import Path
import hashlib
import os
import tempfile
import numpy as np
import trimesh

from kawaii_lab.animation import extract_animation_clips

SUPPORTED = {".obj", ".glb", ".gltf"}


def _read_assimp_buffer(value, dtype, description, *, optional=False):
    if value is None:
        if optional:
            return None
        raise ValueError(f"Assimp no proporcionó datos para {description}.")
    try:
        return np.frombuffer(value, dtype=dtype)
    except (TypeError, ValueError, BufferError) as exc:
        raise ValueError(f"Datos inválidos para {description}: {exc}") from exc


def _resolve_texture_path(model_path: Path, texture_reference):
    """Resolve an FBX texture path from absolute, model-relative or common texture folders."""
    if not texture_reference:
        return None
    raw = str(texture_reference).strip().strip('"')
    if not raw or raw.startswith("*"):
        # Assimp reports embedded FBX images as *0, *1, etc. assimp_py 1.2.0
        # exposes material texture paths but not the embedded image payload.
        return None

    normalized = raw.replace("\\", "/")
    texture_path = Path(normalized)
    filename = texture_path.name
    candidates = []
    if texture_path.is_absolute():
        candidates.append(texture_path)
    candidates.extend([
        model_path.parent / texture_path,
        model_path.parent / filename,
        model_path.parent / "textures" / filename,
        model_path.parent / "Textures" / filename,
        model_path.parent / "texture" / filename,
        model_path.parent / "Texture" / filename,
        model_path.parent / "materials" / filename,
        model_path.parent / "Materials" / filename,
        model_path.parent / "images" / filename,
        model_path.parent / "Images" / filename,
    ])
    seen = set()
    for candidate in candidates:
        try:
            candidate = candidate.resolve()
            key = str(candidate)
            if key in seen:
                continue
            seen.add(key)
            if candidate.is_file():
                return candidate
        except (OSError, RuntimeError):
            continue
    return None


def _extract_embedded_texture(source, texture_reference):
    """Best-effort extraction of embedded FBX image payloads exposed by Assimp."""
    if not texture_reference or not str(texture_reference).strip().startswith("*"):
        return None
    try:
        index = int(str(texture_reference).strip().strip('"')[1:])
    except (TypeError, ValueError):
        return None
    textures = list(getattr(source, "embedded_textures", []) or getattr(source, "textures", []) or [])
    if index < 0 or index >= len(textures):
        return None
    texture = textures[index]
    payload = getattr(texture, "data", None)
    if payload is None:
        payload = getattr(texture, "pc_data", None)
    if payload is None:
        return None
    try:
        raw = bytes(payload)
    except (TypeError, ValueError):
        try:
            raw = np.asarray(payload, dtype=np.uint8).tobytes()
        except Exception:
            return None
    if not raw:
        return None
    extension = str(getattr(texture, "filename", "") or getattr(texture, "name", "") or "")
    suffix = Path(extension).suffix.lower()
    if suffix not in (".png", ".jpg", ".jpeg", ".tga", ".bmp", ".dds"):
        suffix = ".bin"
    cache_dir = Path(tempfile.gettempdir()) / "KawaiiPhysicsLab" / "embedded_textures"
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(raw).hexdigest()[:16]
    target = cache_dir / f"{digest}{suffix}"
    if not target.is_file():
        target.write_bytes(raw)
    return target


def _material_texture_reference(material, assimp_module):
    texture_sets = material.get("TEXTURES") or {}
    texture_types = [
        getattr(assimp_module, "TextureType_DIFFUSE", 1),
        getattr(assimp_module, "TextureType_UNKNOWN", 18),
        getattr(assimp_module, "TextureType_EMISSIVE", 4),
    ]
    for texture_type in texture_types:
        values = texture_sets.get(texture_type)
        if values:
            first = values[0] if isinstance(values, (list, tuple)) else values
            if first:
                return str(first)
    for key in ("TEXTURE_BASE", "TEXTURE_DIFFUSE"):
        value = material.get(key)
        if value:
            if isinstance(value, (list, tuple)):
                value = value[0] if value else None
            if value:
                return str(value)
    return None


def _diffuse_rgba(material):
    value = material.get("COLOR_DIFFUSE")
    if value is None:
        return np.array([1.0, 1.0, 1.0, 1.0], dtype=np.float32)
    try:
        color = np.asarray(list(value), dtype=np.float32).reshape(-1)
    except (TypeError, ValueError):
        return np.array([1.0, 1.0, 1.0, 1.0], dtype=np.float32)
    if color.size < 3 or not np.isfinite(color[:3]).all():
        return np.array([1.0, 1.0, 1.0, 1.0], dtype=np.float32)
    if float(np.max(color[:4])) > 1.0:
        color = color / 255.0
    if color.size == 3:
        color = np.append(color, 1.0)
    return np.clip(color[:4], 0.0, 1.0)


def _sample_texture_vertex_colors(texture_path, uv, diffuse=(1, 1, 1, 1)):
    """Bake the diffuse image into per-vertex colors for the lightweight OpenGL viewport."""
    if uv is None:
        return None
    from PIL import Image

    with Image.open(texture_path) as source_image:
        image = np.asarray(source_image.convert("RGBA"), dtype=np.float32)
    if image.ndim != 3 or image.shape[0] < 1 or image.shape[1] < 1:
        return None

    uv = np.asarray(uv, dtype=np.float64).reshape(-1, 2)
    if not np.isfinite(uv).all():
        return None
    height, width = image.shape[:2]
    # FBX UVs use a bottom-left origin while Pillow images use a top-left origin.
    u_coord = np.where((uv[:, 0] >= 0.0) & (uv[:, 0] <= 1.0), uv[:, 0], np.mod(uv[:, 0], 1.0))
    v_coord = np.where((uv[:, 1] >= 0.0) & (uv[:, 1] <= 1.0), uv[:, 1], np.mod(uv[:, 1], 1.0))
    u = u_coord * max(width - 1, 0)
    v = (1.0 - v_coord) * max(height - 1, 0)
    x0 = np.floor(u).astype(np.int64)
    y0 = np.floor(v).astype(np.int64)
    x1 = np.minimum(x0 + 1, width - 1)
    y1 = np.minimum(y0 + 1, height - 1)
    fx = (u - x0).astype(np.float32)[:, None]
    fy = (v - y0).astype(np.float32)[:, None]
    c00 = image[y0, x0]
    c10 = image[y0, x1]
    c01 = image[y1, x0]
    c11 = image[y1, x1]
    top = c00 * (1.0 - fx) + c10 * fx
    bottom = c01 * (1.0 - fx) + c11 * fx
    sampled = top * (1.0 - fy) + bottom * fy
    tint = np.asarray(diffuse, dtype=np.float32).reshape(1, 4)
    sampled *= tint
    return np.clip(sampled, 0, 255).astype(np.uint8)


def _material_vertex_colors(mesh_item, diffuse):
    color_sets = getattr(mesh_item, "colors", None) or []
    if not color_sets:
        return None
    try:
        color_data = _read_assimp_buffer(
            color_sets[0], np.float32, "colores por vértice", optional=True
        )
        if color_data is None or not color_data.size:
            return None
        raw = color_data.reshape(-1, 4)
    except (TypeError, ValueError, BufferError):
        return None
    if len(raw) != int(mesh_item.num_vertices):
        return None
    if np.nanmax(raw) <= 1.0:
        raw = raw * 255.0
    raw = np.clip(np.nan_to_num(raw), 0, 255)
    return np.clip(raw * np.asarray(diffuse, dtype=np.float32)[None, :] , 0, 255).astype(np.uint8)


def _load_fbx(path: Path):
    try:
        import assimp_py
    except ImportError as exc:
        raise RuntimeError(
            "Falta el módulo FBX incluido en esta compilación. Reinstala Kawaii Physics Lab."
        ) from exc

    flags = (
        assimp_py.Process_Triangulate
        | assimp_py.Process_ValidateDataStructure
        | assimp_py.Process_PopulateArmatureData
    )
    source = assimp_py.import_file(str(path), flags)
    if source is None or not source.meshes:
        raise ValueError("El FBX no contiene mallas importables.")

    bone_names = set()
    total_weights = 0
    total_bones = 0
    uv_sets = 0
    info = []
    for mesh in source.meshes:
        mesh_bones = list(getattr(mesh, "bones", []) or [])
        names = [str(b.name) for b in mesh_bones]
        bone_names.update(names)
        total_bones += len(mesh_bones)
        total_weights += sum(int(b.num_weights) for b in mesh_bones)
        uv_sets = max(uv_sets, len(getattr(mesh, "texcoords", []) or []))
        info.append({
            "name": str(mesh.name or f"Malla {len(info) + 1}"),
            "vertices": int(mesh.num_vertices),
            "faces": int(mesh.num_faces),
            "bones": len(mesh_bones),
            "weights": sum(int(b.num_weights) for b in mesh_bones),
            "uv_sets": len(getattr(mesh, "texcoords", []) or []),
        })

    scene = trimesh.Scene()
    hierarchy = []
    node_counter = 0
    node_meshes = set()
    mesh_materials = {}

    def build_geometry(mesh_item, mesh_index, geom_name):
        vertices_raw = _read_assimp_buffer(
            getattr(mesh_item, "vertices", None), np.float32,
            f"vértices de {geom_name}",
        )
        raw_indices = _read_assimp_buffer(
            getattr(mesh_item, "indices", None), np.uint32,
            f"índices de {geom_name}",
        )
        if vertices_raw.size % 3:
            raise ValueError(f"La malla {geom_name!r} tiene un buffer de vértices incompleto.")
        vertices = vertices_raw.reshape((-1, 3)).copy()
        if int(mesh_item.num_faces) == 0 or raw_indices.size != int(mesh_item.num_faces) * 3:
            return None, None
        faces = raw_indices.reshape((-1, 3)).copy()
        geometry = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)

        material_index = int(getattr(mesh_item, "material_index", 0))
        materials = list(source.materials or [])
        material = materials[material_index] if 0 <= material_index < len(materials) else {}
        diffuse = _diffuse_rgba(material)
        material_name = str(
            material.get("NAME") or material.get("MATERIAL_NAME")
            or f"Material_{material_index + 1}"
        )
        texture_reference = _material_texture_reference(material, assimp_py)
        texture_path = _resolve_texture_path(path, texture_reference)
        if texture_path is None and texture_reference and str(texture_reference).startswith("*"):
            texture_path = _extract_embedded_texture(source, texture_reference)
        uv = None
        texcoords = getattr(mesh_item, "texcoords", None) or []
        if texcoords and texcoords[0] is not None:
            uv_raw = _read_assimp_buffer(
                texcoords[0], np.float32, f"coordenadas UV de {geom_name}",
                optional=True,
            )
            component_info = getattr(mesh_item, "num_uv_components", 2)
            if isinstance(component_info, (list, tuple, np.ndarray)):
                component_info = component_info[0] if len(component_info) else 2
            try:
                components = int(component_info or 2)
            except (TypeError, ValueError):
                components = 2
            if components not in (2, 3):
                components = 2
            if uv_raw is not None and uv_raw.size >= len(vertices) * components:
                uv = uv_raw.reshape((-1, components))[:, :2].copy()
                geometry.visual = trimesh.visual.TextureVisuals(uv=uv)

        colors = None
        texture_error = ""
        texture_loaded = False
        if texture_path is not None and uv is not None:
            try:
                colors = _sample_texture_vertex_colors(texture_path, uv, diffuse)
                texture_loaded = colors is not None
            except Exception as exc:
                texture_error = str(exc)
        if colors is None:
            colors = _material_vertex_colors(mesh_item, diffuse)
        if colors is None and len(vertices):
            colors = np.tile(
                np.clip(diffuse * 255.0, 0, 255).astype(np.uint8),
                (len(vertices), 1),
            )
        if colors is not None:
            geometry.visual = trimesh.visual.ColorVisuals(
                mesh=geometry,
                vertex_colors=colors,
            )

        record = {
            "mesh_index": int(mesh_index),
            "geometry": str(geom_name),
            "material_index": material_index,
            "material_name": material_name,
            "diffuse_color": [float(value) for value in diffuse],
            "texture_reference": str(texture_reference or ""),
            "texture_path": str(texture_path) if texture_path else "",
            "texture_loaded": bool(texture_loaded),
            "texture_embedded": bool(
                texture_reference and str(texture_reference).startswith("*")
                and texture_path is not None
            ),
            "texture_error": texture_error,
            "uv_count": len(texcoords),
            "vertices": int(len(vertices)),
            "faces": int(len(faces)),
        }
        geometry.metadata["kpl_material"] = record.copy()
        geometry.metadata["kpl_scene_transform"] = np.eye(4).tolist()
        return geometry, record

    def visit(node, parent_matrix=None, parent_name=""):
        nonlocal node_counter
        node_counter += 1
        name = str(node.name or f"Nodo_{node_counter}")
        local = np.asarray(node.transformation, dtype=float)
        if local.shape != (4, 4) or not np.isfinite(local).all():
            local = np.eye(4, dtype=float)
        world = local if parent_matrix is None else parent_matrix @ local

        attached = []
        for mesh_index in list(node.mesh_indices or []):
            mesh_index = int(mesh_index)
            if mesh_index < 0 or mesh_index >= len(source.meshes):
                continue
            item = source.meshes[mesh_index]
            geom_name = str(item.name or f"Malla_{mesh_index}")
            instance_name = f"{name}::{geom_name}::{mesh_index}"
            geometry, material_record = build_geometry(item, mesh_index, instance_name)
            if geometry is None:
                continue
            geometry.metadata["kpl_scene_transform"] = world.tolist()
            scene.add_geometry(
                geometry,
                geom_name=instance_name,
                node_name=instance_name,
                transform=world,
            )
            attached.append(geom_name)
            node_meshes.add(mesh_index)
            mesh_materials[mesh_index] = material_record

        hierarchy.append({
            "name": name,
            "parent": parent_name,
            "geometry": ", ".join(attached),
            "kind": "bone" if name in bone_names else "node",
            "mesh_indices": [int(i) for i in list(node.mesh_indices or [])],
            "local_transform": local.tolist(),
            "world_position": world[:3, 3].tolist(),
        })
        for child in list(node.children or []):
            visit(child, world, name)

    visit(source.root_node)

    # Some exporters leave a mesh outside the reachable node graph.
    for mesh_index, mesh in enumerate(source.meshes):
        if mesh_index in node_meshes:
            continue
        name = str(mesh.name or f"Malla_{mesh_index}")
        geometry, material_record = build_geometry(mesh, mesh_index, name)
        if geometry is None:
            continue
        scene.add_geometry(geometry, geom_name=name, node_name=name)
        mesh_materials[mesh_index] = material_record
        hierarchy.append({
            "name": name, "parent": "", "geometry": name, "kind": "node",
            "mesh_indices": [mesh_index], "local_transform": np.eye(4).tolist(),
            "world_position": [0.0, 0.0, 0.0],
        })

    animation_clips = extract_animation_clips(source.animations, str(path))
    animations = [{
        "name": clip.name,
        "duration": clip.duration_seconds,
        "ticks_per_second": clip.ticks_per_second,
        "channels": len(clip.tracks),
    } for clip in animation_clips]

    bone_metadata = {}
    for mesh in source.meshes:
        for bone in list(getattr(mesh, "bones", []) or []):
            bone_metadata.setdefault(str(bone.name), {
                "node_name": getattr(bone, "node_name", None),
                "armature_name": getattr(bone, "armature_name", None),
                "offset_matrix": [list(row) for row in bone.offset_matrix],
                "weight_count": 0,
            })
            bone_metadata[str(bone.name)]["weight_count"] += int(bone.num_weights)

    scene.metadata["kpl_fbx"] = {
        "mesh_count": int(source.num_meshes),
        "bone_count": len(bone_names),
        "mesh_bone_entries": total_bones,
        "weight_count": total_weights,
        "uv_sets": uv_sets,
        "material_count": int(source.num_materials),
        "animation_count": int(source.num_animations),
        "animations": animations,
        "animation_clips": [clip.to_dict() for clip in animation_clips],
        "bones": bone_metadata,
        "mesh_materials": [mesh_materials[index] for index in sorted(mesh_materials)],
        "textured_mesh_count": sum(1 for record in mesh_materials.values() if record.get("texture_loaded")),
        "missing_texture_count": sum(1 for record in mesh_materials.values() if record.get("texture_reference") and not record.get("texture_loaded")),
        "assimp_version": "6.0.5 (assimp_py 1.2.0)",
    }
    return scene, path, info, hierarchy


def iter_scene_meshes(scene):
    """Yield every visible mesh instance with its node transform applied."""
    yielded = 0
    graph = getattr(scene, "graph", None)
    nodes_geometry = (
        list(getattr(graph, "nodes_geometry", []) or []) if graph is not None else []
    )
    for node_name in nodes_geometry:
        transform, geometry_name = graph.get(node_name)
        geometry = scene.geometry.get(geometry_name)
        if geometry is None or not hasattr(geometry, "faces") or not hasattr(geometry, "vertices"):
            continue
        instance = geometry.copy()
        matrix = np.asarray(transform, dtype=float)
        if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
            raise ValueError(f"Transformación de malla inválida en el nodo {node_name!r}.")
        instance.apply_transform(matrix)
        instance.metadata = dict(getattr(geometry, "metadata", {}) or {})
        instance.metadata["kpl_scene_node"] = str(node_name)
        instance.metadata["kpl_geometry_name"] = str(geometry_name)
        instance.metadata["kpl_scene_transform"] = matrix.tolist()
        yielded += 1
        yield instance

    if yielded:
        return

    for geometry_name, geometry in scene.geometry.items():
        if not hasattr(geometry, "faces") or not hasattr(geometry, "vertices"):
            continue
        instance = geometry.copy()
        instance.metadata = dict(getattr(geometry, "metadata", {}) or {})
        instance.metadata["kpl_geometry_name"] = str(geometry_name)
        instance.metadata.setdefault("kpl_scene_transform", np.eye(4).tolist())
        yield instance


def load_model(path):
    path = Path(path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo: {path}")
    suffix = path.suffix.lower()
    if suffix == ".fbx":
        return _load_fbx(path)
    if suffix not in SUPPORTED:
        raise ValueError("Formato no compatible. Usa FBX, OBJ, GLB o glTF.")

    loaded = trimesh.load(str(path), force="scene", process=False)
    scene = loaded if isinstance(loaded, trimesh.Scene) else trimesh.Scene(loaded)
    if not scene.geometry:
        raise ValueError("El archivo no contiene geometría visible.")

    info = []
    for name, mesh in scene.geometry.items():
        info.append({
            "name": str(name),
            "vertices": int(len(mesh.vertices)),
            "faces": int(len(mesh.faces)),
        })

    hierarchy = []
    try:
        graph = scene.graph
        parents = graph.transforms.parents
        for node_name in graph.nodes:
            if node_name == graph.base_frame:
                continue
            try:
                _world_matrix, geometry_name = graph.get(node_name)
            except Exception:
                geometry_name = None
            hierarchy.append({
                "name": str(node_name),
                "parent": str(parents.get(node_name, graph.base_frame)),
                "geometry": str(geometry_name) if geometry_name else "",
                "kind": "node",
                "local_transform": np.eye(4).tolist(),
            })
    except Exception:
        hierarchy = [{
            "name": item["name"], "parent": "", "geometry": item["name"],
            "kind": "node", "local_transform": np.eye(4).tolist(),
        } for item in info]
    return scene, path, info, hierarchy
