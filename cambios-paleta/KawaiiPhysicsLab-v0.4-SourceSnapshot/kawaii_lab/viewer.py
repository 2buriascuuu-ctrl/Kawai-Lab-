"""Visor 3D de Kawaii Physics Lab: malla/materiales al frente y overlays opcionales."""
from __future__ import annotations

import math
import numpy as np
import pyqtgraph.opengl as gl
from PySide6.QtGui import QVector3D


class ModelViewer(gl.GLViewWidget):
    """Viewport 3D con materiales por vértice, cámara, suelo, esqueleto y alambre."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setBackgroundColor("#221e20")
        self._kpl_camera_view = "three_quarter"
        self.setCameraPosition(distance=5.0, elevation=12, azimuth=65)
        self.setToolTip(
            "Navegación: arrastra con el botón izquierdo para orbitar, "
            "con el derecho para desplazar y usa la rueda para acercar o alejar."
        )
        self._bounds_points: list[np.ndarray] = []
        self._mesh_records: list[dict] = []
        self._mesh_items = []
        self._skeleton: list[dict] = []
        self._bone_overrides: dict[str, tuple[float, float, float]] = {}
        self._skeleton_items = []
        self._skeleton_visible = False
        self._wireframe = False
        self._materials_visible = True
        self._selected_mesh_indices: set[int] = set()
        self._highlight_item = None
        self._bone_positions: dict[str, np.ndarray] = {}
        self._grid_item = None
        self._axis_item = None
        self._camera_target = np.zeros(3, dtype=float)
        self._collider_items = []
        self._selected_collider = None

    def clear(self):
        for item in list(self.items):
            try:
                self.removeItem(item)
            except Exception:
                pass
        self._bounds_points.clear()
        self._mesh_records.clear()
        self._mesh_items.clear()
        self._selected_mesh_indices.clear()
        self._skeleton_items.clear()
        self._skeleton = []
        self._bone_overrides = {}
        self._bone_positions = {}
        self._highlight_item = None
        self._grid_item = None
        self._axis_item = None
        self._camera_target = np.zeros(3, dtype=float)
        self._collider_items = []
        self._selected_collider = None
        self.update()

    @property
    def interactor(self):
        # Compatibilidad con las llamadas de la interfaz existente.
        return self

    @property
    def mesh_count(self) -> int:
        return len(self._mesh_records)

    def set_background(self, color):
        self.setBackgroundColor(color)

    @staticmethod
    def _vertex_colors(mesh, vertex_count):
        """Return valid RGBA colors when the importer has created a material preview."""
        visual = getattr(mesh, "visual", None)
        if visual is None:
            return None
        try:
            colors = np.asarray(visual.vertex_colors)
        except Exception:
            return None
        if colors.ndim != 2 or colors.shape[0] != vertex_count or colors.shape[1] < 3:
            return None
        if colors.shape[1] == 3:
            alpha = np.full((len(colors), 1), 255, dtype=np.uint8)
            colors = np.concatenate((colors[:, :3], alpha), axis=1)
        else:
            colors = colors[:, :4]
        if np.issubdtype(colors.dtype, np.floating):
            scale = 1.0 if float(np.nanmax(colors)) <= 1.0 else 255.0
            colors = np.nan_to_num(colors, nan=1.0, posinf=1.0, neginf=0.0) / scale
        else:
            colors = colors.astype(np.float32) / 255.0
        # GLMeshItem uploads float attributes with explicit 0..1 material values.
        # This avoids relying on implicit integer-attribute normalization.
        return np.ascontiguousarray(np.clip(colors, 0.0, 1.0), dtype=np.float32)

    def _create_mesh_item(self, record):
        vertices = record["vertices"]
        faces = record["faces"]
        kwargs = {"vertexes": vertices, "faces": faces}
        if self._materials_visible and record["vertex_colors"] is not None:
            kwargs["vertexColors"] = record["vertex_colors"]
        mesh_data = gl.MeshData(**kwargs)
        item = gl.GLMeshItem(
            meshdata=mesh_data,
            color=record["color"],
            smooth=True,
            computeNormals=True,
            drawFaces=True,
            drawEdges=(self._wireframe or record.get("selected", False)),
            edgeColor=(1.0, 0.42, 0.10, 0.95) if record.get("selected", False) else (0.055, 0.065, 0.08, 0.8),
            shader="shaded",
            glOptions="opaque",
        )
        self.addItem(item)
        return item

    def add_mesh(self, mesh, color="#d8dce5", **kwargs):
        vertices = np.asarray(mesh.vertices, dtype=np.float32)
        faces = np.asarray(mesh.faces, dtype=np.uint32)
        if vertices.ndim != 2 or vertices.shape[1] != 3 or not len(vertices):
            return None
        if faces.ndim != 2 or faces.shape[1] != 3 or not len(faces):
            return None
        if int(faces.max()) >= len(vertices):
            return None
        if not np.isfinite(vertices).all():
            return None

        record = {
            "mesh": mesh,
            "vertices": np.ascontiguousarray(vertices),
            "faces": np.ascontiguousarray(faces),
            "vertex_colors": self._vertex_colors(mesh, len(vertices)),
            "color": color,
            "mesh_index": getattr(mesh, "metadata", {}).get("kpl_material", {}).get("mesh_index"),
            "selected": False,
            "item": None,
        }
        item = self._create_mesh_item(record)
        record["item"] = item
        self._mesh_records.append(record)
        self._mesh_items.append(item)
        self._bounds_points.append(vertices)
        return item

    def set_skinned_mesh_vertices(self, source_mesh_index: int, vertices):
        """Update every displayed instance of one source mesh after CPU skinning."""
        vertices = np.asarray(vertices, dtype=np.float32)
        if vertices.ndim != 2 or vertices.shape[1] != 3 or not np.isfinite(vertices).all():
            raise ValueError("Los vértices deformados deben ser un arreglo Nx3 finito.")
        updated = 0
        for record in self._mesh_records:
            if record.get("mesh_index") != int(source_mesh_index):
                continue
            if len(vertices) != len(record["vertices"]):
                raise ValueError(
                    f"La malla {source_mesh_index} cambió de cantidad de vértices."
                )
            matrix = np.asarray(
                record["mesh"].metadata.get("kpl_scene_transform", np.eye(4)),
                dtype=float,
            )
            if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
                raise ValueError(
                    f"La transformación de instancia de la malla {source_mesh_index} no es válida."
                )
            world_vertices = vertices @ matrix[:3, :3].T + matrix[:3, 3]
            record["vertices"] = np.ascontiguousarray(world_vertices, dtype=np.float32)
            record["item"].setMeshData(
                vertexes=record["vertices"],
                faces=record["faces"],
                vertexColors=record["vertex_colors"],
            )
            updated += 1
        if updated == 0:
            raise KeyError(f"No hay instancias visibles para la malla skinned {source_mesh_index}.")
        self.update()
        return updated

    def set_materials_visible(self, visible: bool):
        self._materials_visible = bool(visible)
        self._rebuild_mesh_items()

    def set_wireframe(self, enabled: bool):
        self._wireframe = bool(enabled)
        for record in self._mesh_records:
            item = record["item"]
            try:
                item.opts["drawEdges"] = self._wireframe or record.get("selected", False)
                item.opts["drawFaces"] = not self._wireframe
                item.opts["edgeColor"] = (
                    (1.0, 0.42, 0.10, 0.95)
                    if record.get("selected", False) else (0.055, 0.065, 0.08, 0.8)
                )
                item.update()
            except Exception:
                pass
        self.update()

    def set_selected_mesh_indices(self, mesh_indices):
        self._selected_mesh_indices = {int(value) for value in (mesh_indices or [])}
        for record in self._mesh_records:
            record["selected"] = record.get("mesh_index") in self._selected_mesh_indices
        self.set_wireframe(self._wireframe)

    def _rebuild_mesh_items(self):
        for item in self._mesh_items:
            try:
                self.removeItem(item)
            except Exception:
                pass
        self._mesh_items.clear()
        for record in self._mesh_records:
            item = self._create_mesh_item(record)
            record["item"] = item
            self._mesh_items.append(item)
        self.update()

    def add_line(self, points, color="#d49aa0", width=3):
        points = np.asarray(points, dtype=np.float32)
        if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2:
            return None
        item = gl.GLLinePlotItem(
            pos=points, color=color, width=float(width),
            antialias=True, mode="line_strip",
        )
        self.addItem(item)
        return item

    def add_points(self, points, color="#d49aa0", point_size=10, **kwargs):
        points = np.asarray(points, dtype=np.float32)
        if points.ndim != 2 or points.shape[1] != 3 or not len(points):
            return None
        item = gl.GLScatterPlotItem(
            pos=points, color=color, size=float(point_size), pxMode=True,
        )
        self.addItem(item)
        return item

    def add_axes(self):
        if self._axis_item is not None:
            return self._axis_item
        item = gl.GLAxisItem()
        item.setSize(1.0, 1.0, 1.0)
        self.addItem(item)
        self._axis_item = item
        return item

    def set_axes_visible(self, visible: bool):
        if visible and self._axis_item is None:
            self.add_axes()
        elif not visible and self._axis_item is not None:
            self.removeItem(self._axis_item)
            self._axis_item = None
        self.update()

    def set_floor_grid_visible(self, visible: bool):
        if visible and self._grid_item is None:
            self._make_floor_grid()
        elif not visible and self._grid_item is not None:
            self.removeItem(self._grid_item)
            self._grid_item = None
        self.update()

    def _make_floor_grid(self):
        if self._grid_item is not None:
            self.removeItem(self._grid_item)
        if self._bounds_points:
            points = np.concatenate(self._bounds_points, axis=0)
            low = points.min(axis=0)
            high = points.max(axis=0)
            center = (low + high) * 0.5
            extent = max(float(np.max(high - low)), 1.0)
            size = extent * 3.5
            spacing = max(extent / 28.0, 0.05)
            floor_z = float(low[2])
            grid = gl.GLGridItem(color=(125, 145, 170, 78), antialias=True)
            grid.setSize(x=size, y=size, z=1)
            grid.setSpacing(x=spacing, y=spacing, z=spacing)
            grid.translate(float(center[0]), float(center[1]), floor_z)
        else:
            grid = gl.GLGridItem(color=(125, 145, 170, 78), antialias=True)
            grid.setSize(x=20, y=20, z=1)
            grid.setSpacing(x=1, y=1, z=1)
        self.addItem(grid)
        self._grid_item = grid

    def set_skeleton(self, hierarchy, overrides=None):
        self._skeleton = list(hierarchy or [])
        self._bone_overrides = dict(overrides or {})
        self._draw_skeleton()

    def set_skeleton_visible(self, visible: bool):
        self._skeleton_visible = bool(visible)
        self._draw_skeleton()

    def set_bone_overrides(self, overrides):
        self._bone_overrides = dict(overrides or {})
        self._draw_skeleton()

    def highlight_bone(self, name):
        if self._highlight_item is not None:
            try:
                self.removeItem(self._highlight_item)
            except Exception:
                pass
            self._highlight_item = None
        position = self._bone_positions.get(name)
        if position is not None:
            self._highlight_item = gl.GLScatterPlotItem(
                pos=np.asarray([position], dtype=np.float32),
                color="#ffad42", size=15, pxMode=True,
            )
            self.addItem(self._highlight_item)
        self.update()

    @staticmethod
    def _rotation_matrix(euler_degrees):
        rx, ry, rz = (math.radians(float(v)) for v in euler_degrees)
        cx, sx = math.cos(rx), math.sin(rx)
        cy, sy = math.cos(ry), math.sin(ry)
        cz, sz = math.cos(rz), math.sin(rz)
        mx = np.array([[1, 0, 0, 0], [0, cx, -sx, 0],
                       [0, sx, cx, 0], [0, 0, 0, 1]], dtype=float)
        my = np.array([[cy, 0, sy, 0], [0, 1, 0, 0],
                       [-sy, 0, cy, 0], [0, 0, 0, 1]], dtype=float)
        mz = np.array([[cz, -sz, 0, 0], [sz, cz, 0, 0],
                       [0, 0, 1, 0], [0, 0, 0, 1]], dtype=float)
        return mz @ my @ mx

    def _draw_skeleton(self):
        for item in self._skeleton_items:
            try:
                self.removeItem(item)
            except Exception:
                pass
        self._skeleton_items.clear()
        self._bone_positions = {}
        if not self._skeleton:
            self.update()
            return

        by_name = {str(n.get("name", "")): n for n in self._skeleton if n.get("name")}
        world = {}

        def resolve(name, visiting=None):
            if name in world:
                return world[name]
            node = by_name.get(name)
            if node is None:
                return np.eye(4)
            visiting = set() if visiting is None else visiting
            if name in visiting:
                return np.eye(4)
            visiting.add(name)
            local = np.asarray(node.get("local_transform", np.eye(4)), dtype=float)
            if local.shape != (4, 4):
                local = np.eye(4)
            override = self._bone_overrides.get(name)
            if override is not None:
                local = local @ self._rotation_matrix(override)
            parent = str(node.get("parent", ""))
            parent_world = resolve(parent, visiting) if parent and parent in by_name else np.eye(4)
            world[name] = parent_world @ local
            visiting.remove(name)
            return world[name]

        for name in by_name:
            resolve(name)

        bone_names = {str(n.get("name")) for n in self._skeleton if n.get("kind") == "bone"}
        for name in bone_names:
            matrix = world.get(name)
            if matrix is not None:
                self._bone_positions[name] = matrix[:3, 3].astype(float)

        if not self._skeleton_visible:
            self.update()
            return

        for name in bone_names:
            node = by_name.get(name, {})
            parent = str(node.get("parent", ""))
            while parent and parent in by_name and parent not in bone_names:
                parent = str(by_name[parent].get("parent", ""))
            if parent in self._bone_positions and name in self._bone_positions:
                line = np.vstack((self._bone_positions[parent], self._bone_positions[name]))
                item = gl.GLLinePlotItem(
                    pos=line.astype(np.float32), color="#ffad42", width=1.7,
                    antialias=True, mode="line_strip",
                )
                self.addItem(item)
                self._skeleton_items.append(item)

        if self._bone_positions:
            cloud = np.asarray(list(self._bone_positions.values()), dtype=np.float32)
            points = gl.GLScatterPlotItem(pos=cloud, color="#ffd18a", size=3.5, pxMode=True)
            self.addItem(points)
            self._skeleton_items.append(points)
        self.update()

    def set_colliders(self, colliders, selected_name=None):
        for item in getattr(self, "_collider_items", []):
            try:
                self.removeItem(item)
            except Exception:
                pass
        self._collider_items = []
        self._selected_collider = selected_name
        for collider in colliders or []:
            if not bool(collider.get("enabled", True)):
                continue
            name = str(collider.get("name", "Collider"))
            kind = str(collider.get("kind", "spherical")).lower()
            center = np.asarray(collider.get("offset_location", [0, 0, 0]), dtype=float)
            if center.shape != (3,) or not np.isfinite(center).all():
                center = np.zeros(3, dtype=float)
            selected = name == selected_name
            color = (0.90, 0.72, 0.36, 0.95) if selected else (0.72, 0.44, 0.48, 0.65)
            if kind == "spherical":
                radius = max(0.0, float(collider.get("radius", 5.0)))
                for axis in range(3):
                    angles = np.linspace(0, 2 * np.pi, 48)
                    ring = np.zeros((len(angles), 3), dtype=float)
                    if axis == 0:
                        ring[:, 1] = np.cos(angles) * radius
                        ring[:, 2] = np.sin(angles) * radius
                    elif axis == 1:
                        ring[:, 0] = np.cos(angles) * radius
                        ring[:, 2] = np.sin(angles) * radius
                    else:
                        ring[:, 0] = np.cos(angles) * radius
                        ring[:, 1] = np.sin(angles) * radius
                    ring += center
                    item = gl.GLLinePlotItem(pos=ring, color=color, width=2.0 if selected else 1.2,
                                             antialias=True, mode="line_strip")
                    self.addItem(item)
                    self._collider_items.append(item)
            elif kind == "capsule":
                radius = max(0.0, float(collider.get("radius", 5.0)))
                length = max(0.0, float(collider.get("length", 10.0)))
                points = np.vstack((
                    center + np.array([0, 0, -length * 0.5]),
                    center,
                    center + np.array([0, 0, length * 0.5]),
                ))
                item = gl.GLLinePlotItem(pos=points, color=color, width=2.0 if selected else 1.2,
                                         antialias=True, mode="line_strip")
                self.addItem(item)
                self._collider_items.append(item)
            elif kind == "planar":
                size = 20.0
                points = np.array([
                    center + [-size, -size, 0], center + [size, -size, 0],
                    center + [size, size, 0], center + [-size, size, 0],
                    center + [-size, -size, 0],
                ], dtype=float)
                item = gl.GLLinePlotItem(pos=points, color=color, width=2.0 if selected else 1.2,
                                         antialias=True, mode="line_strip")
                self.addItem(item)
                self._collider_items.append(item)
        self.update()

    def reset_camera(self):
        if self._bounds_points:
            points = np.concatenate(self._bounds_points, axis=0)
            low = points.min(axis=0)
            high = points.max(axis=0)
            center = (low + high) * 0.5
            extent = np.maximum(high - low, 1e-3)
            radius = max(float(np.linalg.norm(extent)) * 0.5, 0.25)
            distance = max(radius * 2.6, 1.5)
            self._camera_target = center.astype(float)
            self.setCameraPosition(
                pos=QVector3D(float(center[0]), float(center[1]), float(center[2])),
                distance=distance,
            )
            if self._grid_item is not None:
                self._make_floor_grid()
        elif self._bone_positions:
            points = np.asarray(list(self._bone_positions.values()), dtype=float)
            center = points.mean(axis=0)
            self._camera_target = center
            self.setCameraPosition(pos=QVector3D(*map(float, center)), distance=4.0)
        self.update()

    def set_camera_view(self, view_name="front"):
        view_name = str(view_name)
        views = {
            "front": (3, 90),
            "rear": (3, 270),
            "side": (3, 0),
            "three_quarter": (12, 65),
            "top": (88, 90),
        }
        if view_name not in views:
            raise ValueError(f"Vista de cámara desconocida: {view_name}")
        self._kpl_camera_view = view_name
        distance = float(self.opts.get("distance", 5.0))
        elevation, azimuth = views[view_name]
        self.setCameraPosition(
            pos=QVector3D(*map(float, self._camera_target)),
            distance=distance,
            elevation=elevation,
            azimuth=azimuth,
        )
        self.update()

    def render(self):
        self.update()
