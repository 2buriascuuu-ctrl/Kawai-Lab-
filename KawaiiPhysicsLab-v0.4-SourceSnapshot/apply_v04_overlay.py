from __future__ import annotations

import re
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
app_path = root / "kawaii_lab" / "app.py"
project_path = root / "kawaii_lab" / "project.py"

def replace_once(source: str, old: str, new: str, label: str) -> str:
    """Replace one unique patch anchor; fail loudly if the base source changes."""
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"Expected exactly one insertion point for {label}; found {count}."
        )
    return source.replace(old, new, 1)


app = app_path.read_text(encoding="utf-8")

app = app.replace(
    "import pyvista as pv\nfrom pyvistaqt import QtInteractor\n",
    ""
)
app = app.replace(
    "from kawaii_lab.importer import load_model\n",
    "from kawaii_lab.importer import load_model, iter_scene_meshes\n"
    "from kawaii_lab.viewer import ModelViewer\n"
    "from kawaii_lab.fbx_native import export_modified_fbx\n"
)

app = re.sub(
    r"    def _build_model_tab\(self\):.*?(?=    def _build_physics_tab)",
    '''    def _build_model_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)

        left = QVBoxLayout()
        left.addWidget(QLabel("Jerarquía del personaje"))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Hueso / nodo", "Tipo"])
        self.tree.setMinimumWidth(250)
        self.tree.currentItemChanged.connect(self._scene_node_selected)
        left.addWidget(self.tree, 1)

        self.add_bone_button = QPushButton("Crear grupo desde la cadena / añadir hueso")
        self.add_bone_button.clicked.connect(self.add_selected_bone)
        left.addWidget(self.add_bone_button)
        self.model_info = QLabel("No hay ningún modelo importado.\\\\n\\\\nImporta un FBX, GLB, glTF u OBJ.")
        self.model_info.setWordWrap(True)
        left.addWidget(self.model_info)
        layout.addLayout(left, 1)

        center_panel = QWidget(tab)
        center_layout = QVBoxLayout(center_panel)
        center_layout.setContentsMargins(2, 2, 2, 2)
        viewport_toolbar = QHBoxLayout()
        viewport_toolbar.addWidget(QLabel("Viewport"))
        viewport_toolbar.addStretch(1)

        self.materials_toggle = QCheckBox("Materiales")
        self.materials_toggle.setChecked(True)
        self.materials_toggle.setToolTip("Mostrar colores de material y texturas encontradas en el FBX.")
        self.wireframe_toggle = QCheckBox("Alambre")
        self.skeleton_toggle = QCheckBox("Esqueleto")
        self.floor_toggle = QCheckBox("Suelo")
        self.floor_toggle.setChecked(True)
        self.axes_toggle = QCheckBox("Ejes")
        self.materials_toggle.toggled.connect(lambda value: self.viewer.set_materials_visible(value))
        self.wireframe_toggle.toggled.connect(lambda value: self.viewer.set_wireframe(value))
        self.skeleton_toggle.toggled.connect(lambda value: self.viewer.set_skeleton_visible(value))
        self.floor_toggle.toggled.connect(lambda value: self.viewer.set_floor_grid_visible(value))
        self.axes_toggle.toggled.connect(lambda value: self.viewer.set_axes_visible(value))
        viewport_toolbar.addWidget(self.materials_toggle)
        viewport_toolbar.addWidget(self.wireframe_toggle)
        viewport_toolbar.addWidget(self.skeleton_toggle)
        viewport_toolbar.addWidget(self.floor_toggle)
        viewport_toolbar.addWidget(self.axes_toggle)

        front_button = QPushButton("Frente")
        front_button.setMaximumWidth(76)
        front_button.clicked.connect(lambda: self.viewer.set_camera_view("front"))
        side_button = QPushButton("Lado")
        side_button.setMaximumWidth(64)
        side_button.clicked.connect(lambda: self.viewer.set_camera_view("side"))
        camera_button = QPushButton("Enfocar")
        camera_button.setMaximumWidth(76)
        camera_button.clicked.connect(lambda: self.viewer.reset_camera())
        viewport_toolbar.addWidget(front_button)
        viewport_toolbar.addWidget(side_button)
        viewport_toolbar.addWidget(camera_button)
        center_layout.addLayout(viewport_toolbar)

        self.viewer = ModelViewer(tab)
        self.viewer.set_floor_grid_visible(True)
        center_layout.addWidget(self.viewer, 1)
        layout.addWidget(center_panel, 4)

        pose_panel = QWidget()
        pose_layout = QVBoxLayout(pose_panel)
        material_group = QGroupBox("Material Inspector")
        material_layout = QVBoxLayout(material_group)
        self.material_info = QLabel("Importa un personaje para inspeccionar sus materiales y texturas.")
        self.material_info.setWordWrap(True)
        self.material_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        material_layout.addWidget(self.material_info)
        pose_layout.addWidget(material_group)

        pose_layout.addWidget(QLabel("Transformación del hueso seleccionado"))
        self.selected_bone_label = QLabel("Ningún hueso seleccionado")
        self.selected_bone_label.setWordWrap(True)
        pose_layout.addWidget(self.selected_bone_label)
        pose_form = QFormLayout()
        self.bone_rotation_spins = {}
        for axis in ("X", "Y", "Z"):
            spin = QDoubleSpinBox()
            spin.setRange(-180.0, 180.0)
            spin.setDecimals(2)
            spin.setSingleStep(1.0)
            spin.setSuffix("°")
            self.bone_rotation_spins[axis] = spin
            pose_form.addRow(f"Rotación {axis}", spin)
        pose_layout.addLayout(pose_form)
        apply_button = QPushButton("Aplicar transformación")
        apply_button.clicked.connect(self.apply_bone_rotation)
        pose_layout.addWidget(apply_button)
        reset_button = QPushButton("Restablecer hueso")
        reset_button.clicked.connect(self.reset_bone_rotation)
        pose_layout.addWidget(reset_button)
        export_button = QPushButton("Exportar FBX modificado")
        export_button.clicked.connect(self.export_fbx)
        pose_layout.addWidget(export_button)
        pose_layout.addStretch(1)
        pose_panel.setMinimumWidth(245)
        pose_panel.setMaximumWidth(330)
        layout.addWidget(pose_panel, 1)

        self.tabs.addTab(tab, "1 · Personaje 3D")

''',
    app,
    flags=re.S
)

app = re.sub(
    r"        self\.sim_viewer = QtInteractor\(tab\)\n        self\.sim_viewer\.set_background\(\"#171a22\"\)\n        layout\.addWidget\(self\.sim_viewer\.interactor, 1\)",
    '        self.sim_viewer = ModelViewer(tab)\n        self.sim_viewer.add_axes()\n        layout.addWidget(self.sim_viewer, 1)',
    app
)

app = re.sub(
    r"    def _scene_node_selected\(self, current, previous\):.*?(?=    def add_selected_bone)",
    '''    def _scene_node_selected(self, current, previous):
        self.selected_scene_node = (
            current.data(0, Qt.UserRole) if current else ""
        ) or (current.text(0) if current else "")
        self.selected_bone_label.setText(self.selected_scene_node or "Ningún hueso seleccionado")
        if not self.selected_scene_node:
            for spin in self.bone_rotation_spins.values():
                spin.setValue(0.0)
            return
        rotations = self.project.bone_rotations.get(self.selected_scene_node, [0.0, 0.0, 0.0])
        for axis, value in zip(("X", "Y", "Z"), rotations):
            self.bone_rotation_spins[axis].blockSignals(True)
            self.bone_rotation_spins[axis].setValue(float(value))
            self.bone_rotation_spins[axis].blockSignals(False)
        self.viewer.highlight_bone(self.selected_scene_node)

    def apply_bone_rotation(self):
        name = getattr(self, "selected_scene_node", "")
        if not name:
            QMessageBox.information(self, "Selecciona un hueso", "Selecciona un hueso en la jerarquía.")
            return
        node = next((x for x in self.scene_hierarchy if x.get("name") == name), None)
        if node is None or node.get("kind") != "bone":
            QMessageBox.information(self, "No es un hueso", "Selecciona un hueso detectado dentro del esqueleto FBX.")
            return
        value = [self.bone_rotation_spins[axis].value() for axis in ("X", "Y", "Z")]
        if max(abs(v) for v in value) < 1e-4:
            self.project.bone_rotations.pop(name, None)
        else:
            self.project.bone_rotations[name] = value
        self.viewer.set_bone_overrides(self.project.bone_rotations)
        self.viewer.highlight_bone(name)
        self.statusBar().showMessage(f"Transformación aplicada: {name}")

    def reset_bone_rotation(self):
        name = getattr(self, "selected_scene_node", "")
        if not name:
            return
        self.project.bone_rotations.pop(name, None)
        for spin in self.bone_rotation_spins.values():
            spin.setValue(0.0)
        self.viewer.set_bone_overrides(self.project.bone_rotations)
        self.viewer.highlight_bone(name)
        self.statusBar().showMessage(f"Transformación restablecida: {name}")

    def export_fbx(self):
        if not self.project.model_path or Path(self.project.model_path).suffix.lower() != ".fbx":
            QMessageBox.information(
                self, "Se requiere FBX de origen",
                "Importa primero un modelo FBX. Los formatos GLB, glTF y OBJ no se exportan a FBX modificado en esta versión."
            )
            return
        selected_name = getattr(self, "selected_scene_node", "")
        selected_node = next((x for x in self.scene_hierarchy if x.get("name") == selected_name), None)
        if selected_node and selected_node.get("kind") == "bone":
            self.apply_bone_rotation()
        if not self.project.bone_rotations:
            QMessageBox.information(
                self, "Sin modificaciones",
                "Aplica al menos una rotación distinta de cero a un hueso. No se confundirá una copia del original con una exportación modificada."
            )
            return
        source = Path(self.project.model_path)
        default = str(source.with_name(source.stem + "_KPL_Modified.fbx"))
        output, _ = QFileDialog.getSaveFileName(self, "Exportar FBX modificado", default, "FBX (*.fbx)")
        if not output:
            return
        if not output.lower().endswith(".fbx"):
            output += ".fbx"
        try:
            target, report, detail = export_modified_fbx(
                source, output, self.project.bone_rotations
            )
            exported = report.get("exported", {})
            message = (
                f"FBX modificado y verificado.\\\\n\\\\nArchivo: {target}\\\\n"
                f"Mallas: {exported.get('meshes', 0)}\\\\n"
                f"Huesos: {exported.get('bones', 0)}\\\\n"
                f"Pesos: {exported.get('weights', 0)}\\\\n"
                f"Animaciones: {exported.get('animations', 0)}\\\\n"
                f"UV: {exported.get('uv_sets', 0)}"
            )
            QMessageBox.information(self, "Exportación FBX terminada", message)
            self.statusBar().showMessage(f"FBX exportado y reabierto para verificación: {target.name}")
        except Exception as exc:
            QMessageBox.critical(self, "No se pudo exportar el FBX", str(exc))

''',
    app,
    flags=re.S
)

app = re.sub(
    r"    def _show_model\(self, path\):.*?(?=    def _populate_hierarchy)",
    '''    def _show_model(self, path):
        previous_path = Path(self.project.model_path).resolve() if self.project.model_path else None
        scene, actual, info, hierarchy = load_model(path)
        if previous_path and previous_path != Path(actual).resolve():
            self.project.bone_rotations.clear()
            self.project.animation_paths.clear()
        self.scene = scene
        self.scene_info = info
        self.scene_hierarchy = hierarchy
        self.project.model_path = str(actual)
        self.viewer.clear()

        # Preserve every graph instance and its world transform for the viewport.
        for geom in iter_scene_meshes(scene):
            vertices = getattr(geom, "vertices", None)
            faces = getattr(geom, "faces", None)
            if vertices is None or faces is None or len(faces) == 0:
                continue
            self.viewer.add_mesh(geom, color="#b7a4d8")
        self.viewer.set_skeleton(hierarchy, self.project.bone_rotations)
        self.viewer.add_axes()
        self.viewer.reset_camera()
        self.viewer.render()

        total_v = sum(int(x.get("vertices", 0)) for x in info)
        total_f = sum(int(x.get("faces", 0)) for x in info)
        metadata = scene.metadata.get("kpl_fbx", {})
        message = (
            f"Archivo: {actual.name}\\\\nMallas: {len(info)}\\\\nVértices: {total_v:,}\\\\n"
            f"Caras: {total_f:,}\\\\nNodos: {len(hierarchy)}"
        )
        if metadata:
            message += (
                f"\\\\nHuesos: {metadata.get('bone_count', 0)}"
                f"\\\\nPesos de skinning: {metadata.get('weight_count', 0):,}"
                f"\\\\nMateriales: {metadata.get('material_count', 0)}"
                f"\\\\nCanales UV: {metadata.get('uv_sets', 0)}"
                f"\\\\nAnimaciones: {metadata.get('animation_count', 0)}"
            )
            anim_names = [x.get("name", "") for x in metadata.get("animations", [])]
            if anim_names:
                message += "\\\\nClips: " + ", ".join(anim_names[:5])
        else:
            message += "\\\\n\\\\nEl formato importado no expone datos FBX de skinning en este resumen."
        self.model_info.setText(message)
        self._populate_hierarchy(hierarchy)
        self.statusBar().showMessage(f"Modelo cargado: {actual.name}")

''',
    app,
    flags=re.S
)

app = re.sub(
    r"    def add_selected_bone\(self\):.*?(?=    def new_project)",
    '''    def add_selected_bone(self):
        root_bone = getattr(self, "selected_scene_node", "")
        if not root_bone:
            QMessageBox.information(self, "Selecciona un hueso", "Selecciona un hueso dentro del esqueleto.")
            return
        selected = next((x for x in self.scene_hierarchy if x.get("name") == root_bone), None)
        if selected is None or selected.get("kind") != "bone":
            QMessageBox.information(self, "No es un hueso", "Selecciona un hueso detectado del esqueleto.")
            return

        # When no group is active, create one from the selected bone and all bone descendants.
        if self.group_list.currentRow() < 0:
            children = {}
            by_name = {x.get("name"): x for x in self.scene_hierarchy}
            for node in self.scene_hierarchy:
                children.setdefault(node.get("parent", ""), []).append(node.get("name"))

            chain = []
            visited = set()
            def collect(name):
                if not name or name in visited:
                    return
                visited.add(name)
                item = by_name.get(name)
                if item and item.get("kind") == "bone":
                    chain.append(name)
                for child_name in children.get(name, []):
                    collect(child_name)

            collect(root_bone)
            default_name = f"{root_bone}_Physics"
            group_name, ok = QInputDialog.getText(
                self, "Crear grupo de físicas", "Nombre del grupo:", text=default_name
            )
            if not ok or not group_name.strip():
                return
            group = PhysicsGroup(
                name=group_name.strip(),
                root_bone=root_bone,
                bones=chain or [root_bone],
            )
            self.project.groups.append(group)
            self.refresh_groups(len(self.project.groups) - 1)
            self.tabs.setCurrentIndex(1)
            self.statusBar().showMessage(
                f"Grupo '{group.name}' creado con {len(group.bones)} huesos."
            )
            return

        index = self.group_list.currentRow()
        existing = list(self.project.groups[index].bones)
        if root_bone not in existing:
            existing.append(root_bone)
            self.project.groups[index].bones = existing
            self.bones_edit.setPlainText("\\\\n".join(existing))
        if not self.root_bone.text().strip():
            self.root_bone.setText(root_bone)
        self.tabs.setCurrentIndex(1)
        self.statusBar().showMessage(f"Hueso añadido al grupo: {root_bone}")

''',
    app,
    flags=re.S
)

app = app.replace(
    '            detail = "Malla asociada" if node.get("geometry") else "Nodo"',
    '            detail = "Hueso" if node.get("kind") == "bone" else ("Malla asociada" if node.get("geometry") else "Nodo")'
)

app = re.sub(
    r"    def _populate_hierarchy\(self, hierarchy\):.*?(?=    def refresh_groups)",
    '''    def _populate_hierarchy(self, hierarchy):
        self.tree.clear()
        items = {}
        counts = {}
        self.scene_hierarchy = []
        for source_index, node in enumerate(hierarchy):
            raw_name = str(node.get("name", "") or f"Nodo_{source_index + 1}")
            counts[raw_name] = counts.get(raw_name, 0) + 1
            stable_id = raw_name if counts[raw_name] == 1 else f"{raw_name}#{counts[raw_name]}"
            enriched = dict(node)
            enriched["name"] = raw_name
            enriched["stable_id"] = stable_id
            self.scene_hierarchy.append(enriched)
            detail = (
                "Hueso" if enriched.get("kind") == "bone"
                else ("Malla asociada" if enriched.get("geometry") else "Nodo")
            )
            item = QTreeWidgetItem([raw_name, detail])
            item.setData(0, Qt.UserRole, stable_id)
            item.setToolTip(0, stable_id)
            items[stable_id] = item

        parents_by_name = {}
        for node in self.scene_hierarchy:
            raw_parent = str(node.get("parent", ""))
            candidates = [
                candidate for candidate in self.scene_hierarchy
                if str(candidate.get("name", "")) == raw_parent
            ]
            if candidates:
                parents_by_name[node["stable_id"]] = candidates[0].get("stable_id")

        attached = set()
        for node in self.scene_hierarchy:
            item = items[node["stable_id"]]
            parent_id = parents_by_name.get(node["stable_id"])
            parent_item = items.get(parent_id) if parent_id else None
            if parent_item is not None and parent_item is not item:
                parent_item.addChild(item)
                attached.add(node["stable_id"])
        for node in self.scene_hierarchy:
            if node["stable_id"] not in attached:
                self.tree.addTopLevelItem(items[node["stable_id"]])
        self.tree.expandToDepth(1)

''',
    app,
    flags=re.S
)

app = re.sub(
    r"    def _draw_preview_chain\(self, points\):.*?(?=    def reset_preview)",
    '''    def _draw_preview_chain(self, points):
        if self.sim_viewer is None:
            return
        self.sim_viewer.clear()
        base = self._base_chain()
        self.sim_viewer.add_line(base, color="#737b8e", width=3)
        if points is not None:
            self.sim_viewer.add_line(points, color="#c3a5ff", width=5)
            self.sim_viewer.add_points(points, color="#f0d6ff", point_size=12)
        self.sim_viewer.add_points(base, color="#9aa3b7", point_size=7)
        self.sim_viewer.add_axes()
        self.sim_viewer.reset_camera()
        self.sim_viewer.render()

''',
    app,
    flags=re.S
)

# Add the material inspector behavior after the legacy app methods have been replaced.
nl = chr(10)
newline_escape = chr(92) + "n"
material_method_lines = [
    "    def _update_material_inspector(self, node=None):",
    '        if not getattr(self, "material_info", None):',
    "            return",
    "        if self.scene is None:",
    '            self.material_info.setText("Importa un personaje para inspeccionar materiales y texturas.")',
    "            return",
    '        metadata = self.scene.metadata.get("kpl_fbx", {})',
    '        records = list(metadata.get("mesh_materials", []))',
    '        indices = set(int(value) for value in (node or {}).get("mesh_indices", []))',
    "        if indices:",
    '            records = [record for record in records if int(record.get("mesh_index", -1)) in indices]',
    "        if not records:",
    '            records = list(metadata.get("mesh_materials", []))',
    "        if not records:",
    '            self.material_info.setText(f"Sin metadatos de material. Mallas en escena: {len(self.scene.geometry)}")',
    "            return",
    "        lines = []",
    "        seen = set()",
    "        for record in records:",
    '            material = record.get("material_name", "Material")',
    '            texture = record.get("texture_path") or record.get("texture_reference") or ""',
    '            key = (material, texture, tuple(record.get("diffuse_color", [])))',
    "            if key in seen:",
    "                continue",
    "            seen.add(key)",
    "            lines.append(material)",
    "            if texture:",
    '                status = "Cargada" if record.get("texture_loaded") else "No encontrada / no compatible"',
    '                lines.append(f"Textura: {Path(texture).name} · {status}")',
    "                if not record.get('texture_loaded'):",
    '                    lines.append(f"Ruta de origen: {record.get(\'texture_reference\', texture)}")',
    "            else:",
    '                lines.append("Textura: sin mapa difuso; usando color del material")',
    '            rgba = record.get("diffuse_color", [1, 1, 1, 1])',
    "            if len(rgba) >= 3:",
    '                lines.append("Color: " + ", ".join(f"{round(float(v) * 255):03d}" for v in rgba[:3]))',
    '            lines.append("")',
    "            if len(seen) >= 8:",
    "                break",
    '        self.material_info.setText(newline_escape.join(lines).strip())',
]
material_method_lines[-1] = '        self.material_info.setText("' + newline_escape + '".join(lines).strip())'
material_method = nl.join(material_method_lines) + nl
scene_select_anchor = "    def _scene_node_selected(self, current, previous):"
if "    def _update_material_inspector(self, node=None):" not in app:
    app = replace_once(
        app,
        scene_select_anchor,
        material_method + scene_select_anchor,
        "Material inspector method",
    )

selection_line = '        self.selected_bone_label.setText(self.selected_scene_node or "Ningún hueso seleccionado")'
if "self._update_material_inspector(selected_node)" not in app:
    app = replace_once(
        app,
        selection_line,
        selection_line + nl
        + "        selected_node = next((entry for entry in self.scene_hierarchy if entry.get('stable_id') == self.selected_scene_node or entry.get('name') == self.selected_scene_node), None)" + nl
        + "        self._update_material_inspector(selected_node)" + nl
        + "        self.viewer.set_selected_mesh_indices((selected_node or {}).get('mesh_indices', []))",
        "Material inspector selection update",
    )

old_viewport_setup = nl.join([
    "        self.viewer.set_skeleton(hierarchy, self.project.bone_rotations)",
    "        self.viewer.add_axes()",
    "        self.viewer.reset_camera()",
])
new_viewport_setup = nl.join([
    "        self.viewer.set_materials_visible(self.materials_toggle.isChecked())",
    "        self.viewer.set_wireframe(self.wireframe_toggle.isChecked())",
    "        self.viewer.set_skeleton(hierarchy, self.project.bone_rotations)",
    "        self.viewer.set_skeleton_visible(self.skeleton_toggle.isChecked())",
    "        self.viewer.set_floor_grid_visible(self.floor_toggle.isChecked())",
    "        self.viewer.set_axes_visible(self.axes_toggle.isChecked())",
    "        self.viewer.reset_camera()",
])
if old_viewport_setup in app:
    app = replace_once(app, old_viewport_setup, new_viewport_setup, "Viewport display settings")
elif "self.viewer.set_skeleton_visible(self.skeleton_toggle.isChecked())" not in app:
    raise SystemExit("No se encontró el bloque de configuración del viewport.")

old_loaded = nl.join([
    "        self._populate_hierarchy(hierarchy)",
    '        self.statusBar().showMessage(f"Modelo cargado: {actual.name}")',
])
new_loaded = nl.join([
    "        self._populate_hierarchy(hierarchy)",
    "        self._update_material_inspector(None)",
    "        self.statusBar().showMessage(",
    '            f"Modelo cargado: {actual.name} · {self.viewer.mesh_count} mallas visibles"',
    "        )",
])
if old_loaded in app:
    app = replace_once(app, old_loaded, new_loaded, "Material summary after import")

# VTK-only drawing helper is removed; the new viewer draws skeleton chains with OpenGL lines.
app = re.sub(
    r"    def _add_chain_mesh\(self, points, color, width\):.*?(?=    def reset_preview)",
    "",
    app,
    flags=re.S
)

app = replace_once(
    app,
    '    ("gravity_scale", "Gravity Scale (preview)", 20.0, 0.1, 2),\n',
    '    ("gravity_scale", "Gravity Scale (preview)", 20.0, 0.1, 2),\n'
    '    ("gravity_x", "Gravity X (cm/s²)", 100000.0, 10.0, 1),\n'
    '    ("gravity_y", "Gravity Y (cm/s²)", 100000.0, 10.0, 1),\n'
    '    ("gravity_z", "Gravity Z (cm/s²)", 100000.0, 10.0, 1),\n',
    "Unreal gravity vector controls",
)
app = replace_once(
    app,
    "            spin.setRange(0.0, maximum)",
    '            spin.setRange(-maximum if key in ("gravity_x", "gravity_y", "gravity_z") else 0.0, maximum)',
    "Signed Unreal gravity controls",
)
app = replace_once(
    app,
    '        self.wind_enabled = QCheckBox("Enable Wind (preview/reference)")',
    '        self.wind_enabled = QCheckBox("Enable Kawaii Physics wind (local preview simplified)")',
    "Clarify plugin wind preview",
)

if "QtInteractor" in app or "pyvista" in app or "pv." in app:
    raise SystemExit("La interfaz conserva referencias a PyVista/VTK; parche incompleto.")

app_path.write_text(app, encoding="utf-8", newline="\n")

project = project_path.read_text(encoding="utf-8")
project = project.replace("SCHEMA_VERSION = 2", "SCHEMA_VERSION = 4")
project = project.replace("SCHEMA_VERSION = 3", "SCHEMA_VERSION = 4")
project = project.replace("SCHEMA_VERSION = 4", "SCHEMA_VERSION = 5")
project = project.replace(
    '    notes: str = ""\n\n\n@dataclass\nclass Project:',
    '    notes: str = ""\n'
    '    override_keys: list = field(default_factory=list)\n\n\n'
    '@dataclass\nclass Project:',
)
project = project.replace(
    '    notes: str = ""\n\n    def to_dict(self):',
    '    notes: str = ""\n'
    '    bone_rotations: dict = field(default_factory=dict)\n'
    '    animation_paths: list = field(default_factory=list)\n'
    '    colliders: list = field(default_factory=list)\n'
    '    presets: list = field(default_factory=list)\n'
    '    global_physics: dict = field(default_factory=dict)\n'
    '    simulation_config: dict = field(default_factory=dict)\n'
    '    layout_state: dict = field(default_factory=dict)\n'
    '    viewport_state: dict = field(default_factory=dict)\n\n'
    '    def to_dict(self):'
)
project = project.replace(
    '            gdata.setdefault("notes", "")\n',
    '            gdata.setdefault("notes", "")\n'
    '            gdata.setdefault("override_keys", [])\n',
)
project = project.replace(
    '            notes=data.get("notes", ""),\n        )',
    '            notes=data.get("notes", ""),\n'
    '            bone_rotations={str(k): [float(v) for v in values] for k, values in (data.get("bone_rotations") or {}).items() if len(values) == 3},\n'
    '            animation_paths=[str(path) for path in data.get("animation_paths", [])],\n'
    '            colliders=[dict(value) for value in (data.get("colliders") or [])],\n'
    '            presets=[dict(value) for value in (data.get("presets") or [])],\n'
    '            global_physics=dict(data.get("global_physics") or {}),\n'
    '            simulation_config=dict(data.get("simulation_config") or {}),\n'
    '            layout_state=dict(data.get("layout_state") or {}),\n'
    '            viewport_state=dict(data.get("viewport_state") or {}),\n'
    '        )'
)
if (
    "bone_rotations: dict" not in project
    or "animation_paths: list" not in project
    or 'animation_paths=[str(path) for path in data.get("animation_paths", [])]' not in project
):
    raise SystemExit("No se pudo agregar la persistencia de animaciones al proyecto.")
for old, new, label in (
    ('        "damping": 0.15,', '        "damping": 0.1,', "plugin damping default"),
    ('        "stiffness": 0.08,', '        "stiffness": 0.05,', "plugin stiffness default"),
    ('        "world_damping_location": 0.7,', '        "world_damping_location": 0.8,', "plugin location damping default"),
    ('        "world_damping_rotation": 0.7,', '        "world_damping_rotation": 0.8,', "plugin rotation damping default"),
    ('        "teleport_distance_threshold": 0.0,', '        "teleport_distance_threshold": 300.0,', "plugin teleport distance default"),
    ('        "teleport_rotation_threshold": 0.0,', '        "teleport_rotation_threshold": 10.0,', "plugin teleport rotation default"),
    ('        "gravity_scale": 1.0,\n', '        "gravity_x": 0.0,\n        "gravity_y": 0.0,\n        "gravity_z": 0.0,\n        "gravity_scale": 1.0,\n', "Unreal gravity vector defaults"),
    ('        "wind_scale": 0.0,', '        "wind_scale": 1.0,', "plugin wind scale default"),
):
    project = replace_once(project, old, new, label)
project_path.write_text(project, encoding="utf-8", newline="\n")

exporter_path = root / "kawaii_lab" / "exporter.py"
exporter = exporter_path.read_text(encoding="utf-8")
exporter = replace_once(
    exporter,
    '    "planar_constraint": "PlanarConstraint",\n',
    '    "planar_constraint": "PlanarConstraint",\n'
    '    "wind_enabled": "bEnableWind",\n'
    '    "wind_scale": "WindScale",\n',
    "plugin wind export mappings",
)
exporter = exporter.replace(
    'preview_only_keys = {"gravity_scale", "wind_enabled", "wind_scale"}',
    'preview_only_keys = {"gravity_scale"}',
)
if exporter.count('preview_only_keys = {"gravity_scale"}') != 2:
    raise SystemExit("No se pudieron actualizar los parámetros de previsualización del exportador.")
exporter = replace_once(
    exporter,
    '        mapped = {PARAMETER_MAP.get(key, key): value for key, value in group.params.items()\n'
    '                  if key not in preview_only_keys}\n',
    '        gravity_keys = {"gravity_x", "gravity_y", "gravity_z"}\n'
    '        mapped = {PARAMETER_MAP.get(key, key): value for key, value in group.params.items()\n'
    '                  if key not in preview_only_keys | gravity_keys}\n'
    '        mapped["Gravity"] = {axis.upper(): group.params.get(f"gravity_{axis}", 0.0)\n'
    '                             for axis in ("x", "y", "z")}\n',
    "universal export gravity vector",
)
exporter = replace_once(
    exporter,
    '        for key, value in group.params.items():\n'
    '            if key not in preview_only_keys:\n'
    '                lines.append(f"| {PARAMETER_MAP.get(key, key)} | {value} |")\n',
    '        gravity_keys = {"gravity_x", "gravity_y", "gravity_z"}\n'
    '        for key, value in group.params.items():\n'
    '            if key not in preview_only_keys | gravity_keys:\n'
    '                lines.append(f"| {PARAMETER_MAP.get(key, key)} | {value} |")\n'
    "        gravity = \", \".join(f\"{axis.upper()}={group.params.get('gravity_' + axis, 0.0)}\"\n"
    '                             for axis in ("x", "y", "z"))\n'
    '        lines.append(f"| Gravity | ({gravity}) |")\n',
    "universal report gravity vector",
)
exporter_path.write_text(exporter, encoding="utf-8", newline="\n")

main_entry = root / "kawaii_lab" / "__main__.py"
main_entry.write_text(
    """from pathlib import Path
import os
import sys
import tempfile

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDockWidget
from kawaii_lab.app import MainWindow
from kawaii_lab.editor_shell import install_editor_shell

def apply_product_identity(window):
    # Apply the persistent editor shell, icon and theme to a main window.
    install_editor_shell(window)
    app_dir = Path(__file__).resolve().parent
    roots = []
    bundled_root = getattr(sys, "_MEIPASS", None)
    if bundled_root:
        roots.append(Path(bundled_root))
    roots.extend((app_dir.parent, Path(sys.executable).resolve().parent))
    icon_candidates = []
    for root in dict.fromkeys(roots):
        icon_candidates.extend((
            root / "kawaii_lab" / "assets" / "kpl_logo_render.png",
            root / "assets" / "kawaii_physics_lab.ico",
            root / "kawaii_lab" / "assets" / "kpl_logo.svg",
        ))
    theme_path = app_dir / "theme.qss"
    for icon_path in icon_candidates:
        if not icon_path.is_file():
            continue
        icon = QIcon(str(icon_path))
        if not icon.isNull():
            window.setWindowIcon(icon)
            window._kpl_icon_path = str(icon_path)
            break
    else:
        raise FileNotFoundError(
            "No se encontró un icono KPL compatible en los recursos de la aplicación."
        )
    window.setWindowTitle("Kawaii Physics Lab")
    if theme_path.is_file():
        window.setStyleSheet(theme_path.read_text(encoding="utf-8"))

def _install_product_identity():
    if getattr(MainWindow, "_kpl_identity_installed", False):
        return
    original_init = MainWindow.__init__
    def branded_init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        apply_product_identity(self)
    MainWindow.__init__ = branded_init
    MainWindow._kpl_identity_installed = True

if "--self-test" in sys.argv:
    _install_product_identity()

if "--self-test" in sys.argv:
    from PySide6.QtWidgets import QApplication
    from PIL import Image

    # A stage file makes a frozen/windowed startup failure diagnosable on CI.
    stage_file = Path(tempfile.gettempdir()) / "KPL-self-test-stage.txt"
    def mark(stage):
        stage_file.write_text(stage, encoding="utf-8")

    mark("imports-ok")
    smoke_image = Image.new("RGBA", (2, 2), (255, 0, 0, 255))
    assert smoke_image.getpixel((0, 0)) == (255, 0, 0, 255)
    application = QApplication(["KawaiiPhysicsLab"])
    mark("qapplication-created")
    window = MainWindow()
    mark("mainwindow-created")
    def check(name, condition):
        mark("checking:" + name)
        if not condition:
            mark("failed:" + name)
            os._exit(2)
        mark("passed:" + name)

    try:
        check("viewer-exists", window.viewer is not None)
        check("central-viewport-is-viewer", window.kpl_viewport is window.viewer)
        check("viewport-replaces-tabs-as-central", window.centralWidget() is not window.tabs)
        check("outliner-dock", window.findChild(QDockWidget, "kplSceneOutlinerDock") is not None)
        check("details-dock", window.findChild(QDockWidget, "kplDetailsDock") is not None)
        check("timeline-dock", window.findChild(QDockWidget, "kplTimelineOnlyDock") is not None)
        check("simulation-viewer", window.sim_viewer is not None)
        check("scene-tree", window.tree is not None)
        check("selected-bone-inspector", window.selected_bone_label is not None)
        check("material-inspector", window.material_info is not None)
        check("materials-toggle-default", window.materials_toggle.isChecked())
        check("skeleton-toggle-default", not window.skeleton_toggle.isChecked())
        check("floor-toggle-default", window.floor_toggle.isChecked())
        check("viewer-material-api", callable(window.viewer.set_materials_visible))
        check("viewer-skeleton-api", callable(window.viewer.set_skeleton_visible))
        check("window-title", window.windowTitle() == "Kawaii Physics Lab")
        check("window-logo", not window.windowIcon().isNull())
        mark("assertions-passed")
        os._exit(0)
    except BaseException as exc:
        mark("exception:" + type(exc).__name__ + ":" + str(exc))
        os._exit(3)

from kawaii_lab.app import main

if __name__ == "__main__":
    _install_product_identity()
    main()
""",
    encoding="utf-8",
    newline=None,
)
print("Interfaz, identidad visual, persistencia de rotaciones y dependencias actualizadas.")

requirements = """PySide6-Essentials>=6.7,<7
pyqtgraph>=0.13.7
PyOpenGL>=3.1.7
trimesh>=4.4
Pillow>=10.0,<13
numpy>=1.26
assimp_py==1.2.0
pytest>=8.0
pyinstaller>=6.10
"""
(root / "requirements.txt").write_text(requirements, encoding="utf-8", newline="\n")
print("Interfaz, persistencia de rotaciones y dependencias actualizadas.")
