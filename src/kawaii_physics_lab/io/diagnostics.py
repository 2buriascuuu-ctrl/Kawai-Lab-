"""Human-readable diagnostics for validating imported FBX scene data."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from kawaii_physics_lab.io.fbx_importer import FBXImportError, import_fbx
from kawaii_physics_lab.scene import ImportedScene, NodeData


def _count_nodes(node: NodeData) -> int:
    return 1 + sum(_count_nodes(child) for child in node.children)


def build_fbx_report(scene: ImportedScene) -> dict:
    """Return a JSON-serializable inventory of an imported scene."""
    meshes = []
    total_vertices = 0
    total_triangles = 0
    total_bones = 0
    total_influences = 0
    total_uv_channels = 0
    total_color_channels = 0
    empty_meshes = []

    for mesh in scene.meshes:
        vertex_count = int(len(mesh.vertices))
        triangle_count = int(len(mesh.faces))
        bone_count = int(len(mesh.bones))
        influence_count = sum(int(len(bone.weights)) for bone in mesh.bones)
        uv_count = len(mesh.texcoords)
        color_count = len(mesh.colors)
        total_vertices += vertex_count
        total_triangles += triangle_count
        total_bones += bone_count
        total_influences += influence_count
        total_uv_channels += uv_count
        total_color_channels += color_count
        if vertex_count == 0 or triangle_count == 0:
            empty_meshes.append(mesh.name)
        meshes.append({
            "name": mesh.name,
            "vertices": vertex_count,
            "triangles": triangle_count,
            "material_index": int(mesh.material_index),
            "bones": bone_count,
            "weight_influences": influence_count,
            "uv_channels": uv_count,
            "color_channels": color_count,
            "has_normals": mesh.normals is not None,
            "has_tangents": mesh.tangents is not None,
            "has_bitangents": mesh.bitangents is not None,
        })

    clips = []
    for clip in scene.animations:
        clips.append({
            "name": clip.name,
            "duration_seconds": float(clip.duration_seconds),
            "ticks_per_second": float(clip.ticks_per_second),
            "tracks": len(clip.tracks),
            "position_keys": sum(
                len(track.positions.times) for track in clip.tracks if track.positions
            ),
            "rotation_keys": sum(
                len(track.rotations.times) for track in clip.tracks if track.rotations
            ),
            "scale_keys": sum(
                len(track.scales.times) for track in clip.tracks if track.scales
            ),
        })

    return {
        "source": scene.source_path,
        "importer": {
            "name": scene.importer_name,
            "version": scene.importer_version,
        },
        "nodes": {"count": _count_nodes(scene.root_node)},
        "meshes": {
            "count": len(scene.meshes),
            "with_geometry": sum(
                1 for mesh in scene.meshes if len(mesh.vertices) and len(mesh.faces)
            ),
            "empty": empty_meshes,
            "items": meshes,
        },
        "geometry": {
            "vertices": total_vertices,
            "triangles": total_triangles,
            "uv_channels": total_uv_channels,
            "color_channels": total_color_channels,
        },
        "skeleton": {
            "bones": total_bones,
            "weight_influences": total_influences,
        },
        "materials": {
            "count": len(scene.materials),
            "names": [material.name for material in scene.materials],
        },
        "animations": {"count": len(clips), "clips": clips},
        "warnings": list(scene.warnings),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="kpl-inspect-fbx",
        description="Import an FBX and write a structural validation report.",
    )
    parser.add_argument("fbx", type=Path, help="Path to the FBX file to inspect.")
    parser.add_argument(
        "--output", "-o", type=Path,
        help="Write the JSON report to this path instead of standard output.",
    )
    args = parser.parse_args(argv)

    try:
        report = build_fbx_report(import_fbx(args.fbx))
        payload = json.dumps(report, indent=2, ensure_ascii=False) + "\\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
        return 0
    except (FBXImportError, OSError, ValueError) as exc:
        sys.stderr.write(f"FBX inspection failed: {exc}\\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
