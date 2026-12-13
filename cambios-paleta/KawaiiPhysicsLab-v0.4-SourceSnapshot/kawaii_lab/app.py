"""Interfaz de escritorio de Kawaii Physics Lab."""
import json
import sys
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QBrush
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QFileDialog, QMessageBox, QTreeWidget, QTreeWidgetItem, QTabWidget,
    QFormLayout, QDoubleSpinBox, QLineEdit, QComboBox, QListWidget, QInputDialog,
    QCheckBox, QPlainTextEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QGroupBox, QSplitter, QAbstractItemView, QSpinBox, QScrollArea,
)

from kawaii_lab.project import Project, PhysicsGroup, CURVE_PARAMETERS
from kawaii_lab.importer import load_model, iter_scene_meshes
from kawaii_lab.viewer import ModelViewer
from kawaii_lab.fbx_native import export_modified_fbx
from kawaii_lab.exporter import export_universal, export_report
from kawaii_lab.unreal_export import PROFILES, ExportError, export_unreal_package
from kawaii_lab.physics import simulate_chain, evaluate_curve
from kawaii_lab.paths import backups_dir


PARAMETER_FIELDS = [
    ("damping", "Damping", 1.0, 0.01, 3),
    ("stiffness", "Stiffness", 1.0, 0.01, 3),
    ("world_damping_location", "World Damping Location", 1.0, 0.01, 3),
    ("world_damping_rotation", "World Damping Rotation", 1.0, 0.01, 3),
    ("collision_radius", "Collision Radius", 100.0, 0.1, 3),
    ("limit_angle", "Limit Angle (°)", 360.0, 1.0, 1),
    ("target_frame_rate", "Target Frame Rate", 240.0, 1.0, 0),
    ("warm_up_frames", "Warm Up Frames", 1000.0, 1.0, 0),
    ("teleport_distance_threshold", "Teleport Distance Threshold", 100000.0, 1.0, 3),
    ("teleport_rotation_threshold", "Teleport Rotation Threshold", 360.0, 1.0, 1),
    ("dummy_bone_length", "Dummy Bone Length", 100.0, 0.1, 3),
    ("gravity_scale", "Gravity Scale (preview)", 20.0, 0.1, 2),
    ("gravity_x", "Gravity X (cm/s²)", 100000.0, 10.0, 1),
    ("gravity_y", "Gravity Y (cm/s²)", 100000.0, 10.0, 1),
    ("gravity_z", "Gravity Z (cm/s²)", 100000.0, 10.0, 1),
    ("wind_scale", "Wind Scale", 100.0, 0.1, 2),
]

CURVE_LABELS = {
    "damping": "Damping Curve Data",
    "stiffness": "Stiffness Curve Data",
    "world_damping_location": "World Damping Location Curve Data",
    "world_damping_rotation": "World Damping Rotation Curve Data",
    "collision_radius": "Collision Radius Curve Data",
    "limit_angle": "Limit Angle Curve Data",
}


class CurveCanvas(QWidget):
    """Vista sencilla para visualizar la curva seleccionada."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(170)
        self.points = [(0.0, 1.0), (1.0, 1.0)]

    def set_points(self, points):
        self.points = sorted([(float(p["x"]), float(p["y"])) for p in points], key=lambda x: x[0])
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor("#1c1017"))
        area = self.rect().adjusted(34, 14, -14, -26)
        painter.setPen(QPen(QColor("#55303a"), 1))
        for i in range(5):
            x = area.left() + area.width() * i / 4
            y = area.top() + area.height() * i / 4
            painter.drawLine(int(x), area.top(), int(x), area.bottom())
            painter.drawLine(area.left(), int(y), area.right(), int(y))
        painter.setPen(QPen(QColor("#c8b7a6"), 1))
        painter.drawText(QRectF(0, area.top(), 28, 16), Qt.AlignRight, "1.0")
        painter.drawText(QRectF(0, area.center().y()-8, 28, 16), Qt.AlignRight, "0.5")
        painter.drawText(QRectF(0, area.bottom()-8, 28, 16), Qt.AlignRight, "0.0")
        painter.drawText(QRectF(area.left()-5, area.bottom()+5, 24, 18), Qt.AlignLeft, "0")
        painter.drawText(QRectF(area.right()-14, area.bottom()+5, 24, 18), Qt.AlignLeft, "1")
        if len(self.points) >= 1:
            coords = []
            for x, y in self.points:
                px = area.left() + max(0.0, min(1.0, x)) * area.width()
                py = area.bottom() - max(0.0, min(1.0, y)) * area.height()
                coords.append((int(px), int(py)))
            painter.setPen(QPen(QColor("#d49aa0"), 3))
            for a, b in zip(coords, coords[1:]):
                painter.drawLine(a[0], a[1], b[0], b[1])
            painter.setBrush(QBrush(QColor("#f3e9da")))
            painter.setPen(QPen(QColor("#d49aa0"), 1))
            for x, y in coords:
                painter.drawEllipse(x-4, y-4, 8, 8)


class MainWindow(QMainWindow):
    def __init__(self, initial_file=None):
        super().__init__()
        self.setWindowTitle("Kawaii Physics Lab")
        self.resize(1500, 940)
        self.project = Project()
        self.project_file = None
        self.scene = None
        self.scene_info = []
        self.scene_hierarchy = []
        self.preset_data = {}
        self._loading_group = False
        self._active_group_index = -1
        self._loaded_curve_key = None
        self.viewer = None
        self.sim_viewer = None
        self._build_ui()
        self._style()
        self.statusBar().showMessage("Listo · Crea un proyecto o importa un personaje")
        if initial_file:
            self._open_project_path(initial_file)

    def _build_ui(self):
        central = QWidget()
        root = QVBoxLayout(central)
        toolbar = QHBoxLayout()
        title = QLabel("KAWAII PHYSICS LAB")
        title.setStyleSheet("font-size:21px;font-weight:900;letter-spacing:2px;color:#f3e9da")
        toolbar.addWidget(title)
        toolbar.addStretch()
        for label, fn in [
            ("Nuevo proyecto", self.new_project), ("Abrir", self.open_project),
            ("Guardar", self.save_project), ("Importar personaje", self.import_model),
            ("Exportar perfil", self.export_profile),
            ("Exportar a Unreal", self.export_unreal),
        ]:
            button = QPushButton(label)
            button.clicked.connect(fn)
            toolbar.addWidget(button)
        root.addLayout(toolbar)

        self.tabs = QTabWidget()
        self._build_model_tab()
        self._build_physics_tab()
        self._build_curves_tab()
        self._build_presets_tab()
        self._build_simulation_tab()
        self._build_compare_tab()
        self._build_export_tab()
        root.addWidget(self.tabs)
        self.setCentralWidget(central)

    def _build_model_tab(self):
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
        self.model_info = QLabel("No hay ningún modelo importado.\n\nImporta un FBX, GLB, glTF u OBJ.")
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

    def _build_physics_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        side = QVBoxLayout()
        side.addWidget(QLabel("Grupos de físicas"))
        self.group_list = QListWidget()
        self.group_list.currentRowChanged.connect(self.load_group)
        side.addWidget(self.group_list, 1)
        for label, fn in [("Crear grupo", self.add_group), ("Renombrar", self.rename_group),
                          ("Eliminar", self.delete_group), ("Guardar cambios del grupo", self.update_group)]:
            b = QPushButton(label)
            b.clicked.connect(fn)
            side.addWidget(b)
        layout.addLayout(side, 1)

        editor_content = QWidget()
        form = QFormLayout(editor_content)
        self.group_name = QLineEdit()
        self.root_bone = QLineEdit()
        self.bones_edit = QPlainTextEdit()
        self.bones_edit.setPlaceholderText("Un hueso por línea. También puedes seleccionar nodos en la pestaña Personaje 3D.")
        self.bones_edit.setMaximumHeight(100)
        self.exclude_edit = QPlainTextEdit()
        self.exclude_edit.setPlaceholderText("Huesos excluidos, uno por línea (y sus descendientes en Kawaii Physics).")
        self.exclude_edit.setMaximumHeight(75)
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setMaximumHeight(65)
        form.addRow("Nombre del grupo", self.group_name)
        form.addRow("Root Bone", self.root_bone)
        form.addRow("Huesos de referencia", self.bones_edit)
        form.addRow("Exclude Bones", self.exclude_edit)
        self.spins = {}
        for key, label, maximum, step, decimals in PARAMETER_FIELDS:
            spin = QDoubleSpinBox()
            spin.setRange(-maximum if key in ("gravity_x", "gravity_y", "gravity_z") else 0.0, maximum)
            spin.setDecimals(decimals)
            spin.setSingleStep(step)
            self.spins[key] = spin
            form.addRow(label, spin)
        self.axis = QComboBox()
        self.axis.addItems(["+X", "-X", "+Y", "-Y", "+Z", "-Z"])
        form.addRow("Bone Forward Axis", self.axis)
        self.planar = QComboBox()
        self.planar.addItems(["Disabled", "X", "Y", "Z"])
        form.addRow("Planar Constraint", self.planar)
        self.update_game = QCheckBox("Update Physics Settings In Game")
        self.reset_missing = QCheckBox("Reset Bone Transform When Bone Not Found")
        self.wind_enabled = QCheckBox("Enable Kawaii Physics wind (local preview simplified)")
        form.addRow(self.update_game)
        form.addRow(self.reset_missing)
        form.addRow(self.wind_enabled)
        form.addRow("Notas", self.notes_edit)
        splitter = QSplitter(Qt.Vertical)
        editor_scroll = QScrollArea()
        editor_scroll.setWidgetResizable(True)
        editor_scroll.setWidget(editor_content)
        splitter.addWidget(editor_scroll)
        helper = QLabel(
            "Consejo: Root Bone es el hueso padre de la cadena; Kawaii Physics controla sus descendientes. "
            "Los nombres escritos aquí deben coincidir exactamente con el esqueleto del personaje."
        )
        helper.setWordWrap(True)
        helper.setStyleSheet("color:#b9bfd0;padding:8px")
        splitter.addWidget(helper)
        splitter.setStretchFactor(0, 1)
        layout.addWidget(splitter, 3)
        self.tabs.addTab(tab, "2 · Grupos y parámetros")

    def _build_curves_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        description = QLabel(
            "Las curvas multiplican el parámetro seleccionado según la posición normalizada del hueso "
            "a lo largo de la cadena (0 = raíz, 1 = extremo). Edita los puntos X/Y de la tabla."
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        row = QHBoxLayout()
        row.addWidget(QLabel("Curva"))
        self.curve_selector = QComboBox()
        for key in CURVE_PARAMETERS:
            self.curve_selector.addItem(CURVE_LABELS[key], key)
        self.curve_selector.currentIndexChanged.connect(self.load_curve)
        row.addWidget(self.curve_selector, 1)
        layout.addLayout(row)
        self.curve_canvas = CurveCanvas()
        layout.addWidget(self.curve_canvas)
        self.curve_table = QTableWidget(0, 2)
        self.curve_table.setHorizontalHeaderLabels(["Posición X (0–1)", "Multiplicador Y (0–1)"])
        self.curve_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.curve_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.curve_table, 1)
        actions = QHBoxLayout()
        add = QPushButton("Añadir punto")
        add.clicked.connect(self.add_curve_point)
        remove = QPushButton("Eliminar punto seleccionado")
        remove.clicked.connect(self.remove_curve_point)
        apply = QPushButton("Aplicar curva al grupo")
        apply.clicked.connect(self.update_curve)
        actions.addWidget(add)
        actions.addWidget(remove)
        actions.addStretch()
        actions.addWidget(apply)
        layout.addLayout(actions)
        self.curve_table.itemChanged.connect(self._curve_table_changed)
        self.tabs.addTab(tab, "3 · Curvas")

    def _build_presets_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.addWidget(QLabel("Presets iniciales. Selecciona uno y aplícalo al grupo activo."))
        self.presets = QListWidget()
        layout.addWidget(self.presets, 1)
        button = QPushButton("Aplicar preset al grupo")
        button.clicked.connect(self.apply_preset)
        layout.addWidget(button)
        self._load_presets()
        self.tabs.addTab(tab, "4 · Presets")

    def _build_simulation_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        info = QLabel(
            "Vista previa local de una cadena de prueba. Usa los valores del grupo activo para observar "
            "tendencias de damping, stiffness y gravedad. No es una réplica exacta del solver de Unreal."
        )
        info.setWordWrap(True)
        layout.addWidget(info)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Segmentos"))
        self.sim_segments = QSpinBox()
        self.sim_segments.setRange(2, 20)
        self.sim_segments.setValue(7)
        controls.addWidget(self.sim_segments)
        controls.addWidget(QLabel("Pasos"))
        self.sim_steps = QSpinBox()
        self.sim_steps.setRange(1, 120)
        self.sim_steps.setValue(30)
        controls.addWidget(self.sim_steps)
        run = QPushButton("Ejecutar previsualización")
        run.clicked.connect(self.run_preview)
        controls.addWidget(run)
        reset = QPushButton("Restablecer cadena")
        reset.clicked.connect(self.reset_preview)
        controls.addWidget(reset)
        controls.addStretch()
        layout.addLayout(controls)
        self.sim_viewer = ModelViewer(tab)
        self.sim_viewer.add_axes()
        layout.addWidget(self.sim_viewer, 1)
        self._draw_preview_chain(None)
        self.tabs.addTab(tab, "5 · Simulación")

    def _build_compare_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.addWidget(QLabel("Compara dos grupos del proyecto para comprobar qué cambia entre configuraciones."))
        selectors = QHBoxLayout()
        selectors.addWidget(QLabel("Configuración A"))
        self.compare_a = QComboBox()
        self.compare_a.currentIndexChanged.connect(self.compare_groups)
        selectors.addWidget(self.compare_a, 1)
        selectors.addWidget(QLabel("Configuración B"))
        self.compare_b = QComboBox()
        self.compare_b.currentIndexChanged.connect(self.compare_groups)
        selectors.addWidget(self.compare_b, 1)
        layout.addLayout(selectors)
        self.compare_table = QTableWidget(0, 4)
        self.compare_table.setHorizontalHeaderLabels(["Parámetro", "A", "B", "Diferencia B-A"])
        self.compare_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.compare_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.compare_table, 1)
        self.tabs.addTab(tab, "6 · Comparación A/B")
        self._refresh_compare_groups()

    def _refresh_compare_groups(self):
        if not hasattr(self, "compare_a"):
            return
        names = [group.name for group in self.project.groups]
        for combo, previous in ((self.compare_a, self.compare_a.currentIndex()),
                                (self.compare_b, self.compare_b.currentIndex())):
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(names)
            if names:
                combo.setCurrentIndex(max(0, min(previous, len(names)-1)))
            combo.blockSignals(False)
        if len(names) > 1 and self.compare_b.currentIndex() == self.compare_a.currentIndex():
            self.compare_b.setCurrentIndex(1)
        self.compare_groups()

    def compare_groups(self, *_):
        if not hasattr(self, "compare_table"):
            return
        a = self.compare_a.currentIndex()
        b = self.compare_b.currentIndex()
        if a < 0 or b < 0 or a >= len(self.project.groups) or b >= len(self.project.groups):
            self.compare_table.setRowCount(0)
            return
        group_a = self.project.groups[a]
        group_b = self.project.groups[b]
        rows = []
        for key, label, *_ in PARAMETER_FIELDS:
            va = group_a.params.get(key, 0)
            vb = group_b.params.get(key, 0)
            try:
                diff = f"{float(vb)-float(va):+.3f}"
            except (TypeError, ValueError):
                diff = "—" if va == vb else "Distinto"
            rows.append((label, str(va), str(vb), diff))
        for key, label, va, vb in (
            ("root_bone", "Root Bone", group_a.root_bone, group_b.root_bone),
            ("bone_forward_axis", "Bone Forward Axis", group_a.params.get("bone_forward_axis"), group_b.params.get("bone_forward_axis")),
            ("planar_constraint", "Planar Constraint", group_a.params.get("planar_constraint"), group_b.params.get("planar_constraint")),
            ("exclude_bones", "Exclude Bones", ", ".join(group_a.exclude_bones), ", ".join(group_b.exclude_bones)),
        ):
            rows.append((label, str(va), str(vb), "—" if va == vb else "Distinto"))
        self.compare_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            for col, value in enumerate(row):
                self.compare_table.setItem(row_index, col, QTableWidgetItem(value))

    def _build_export_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.addWidget(QLabel("Exportación para preparar la configuración en Unreal Engine 4.27."))
        notice = QLabel(
            "El exportador crea un perfil auxiliar y un informe para copiar los valores al nodo "
            "KawaiiPhysics 1.11.1 dentro del Animation Blueprint. No crea un asset de Unreal ni modifica el juego."
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)
        json_button = QPushButton("Generar perfil universal JSON")
        json_button.clicked.connect(self.export_profile)
        report_button = QPushButton("Generar informe de parámetros (Markdown)")
        report_button.clicked.connect(self.export_report_file)
        layout.addWidget(json_button)
        layout.addWidget(report_button)
        layout.addStretch()
        self.tabs.addTab(tab, "7 · Exportador")

    def _style(self):
        self.setStyleSheet("""
            QMainWindow,QWidget { background:#20232d;color:#e8eaf0;font-size:10pt; }
            QTabWidget::pane { border:1px solid #3b4050; }
            QTabBar::tab { background:#292e3a;padding:10px 16px;margin-right:3px; }
            QTabBar::tab:selected { background:#6b1f2e;color:#fbf5ea; }
            QPushButton { background:#414b63;border:1px solid #58627a;border-radius:6px;padding:8px 12px; }
            QPushButton:hover { background:#596783; }
            QLineEdit,QDoubleSpinBox,QComboBox,QTreeWidget,QListWidget,QPlainTextEdit,QTableWidget,QSpinBox {
                background:#1c1017;border:1px solid #55303a;border-radius:4px;padding:5px;
            }
            QHeaderView::section { background:#303747;color:#e8eaf0;padding:6px;border:0; }
            QCheckBox { spacing:8px; }
        """)

    def _update_material_inspector(self, node=None):
        if not getattr(self, "material_info", None):
            return
        if self.scene is None:
            self.material_info.setText("Importa un personaje para inspeccionar materiales y texturas.")
            return
        metadata = self.scene.metadata.get("kpl_fbx", {})
        records = list(metadata.get("mesh_materials", []))
        indices = set(int(value) for value in (node or {}).get("mesh_indices", []))
        if indices:
            records = [record for record in records if int(record.get("mesh_index", -1)) in indices]
        if not records:
            records = list(metadata.get("mesh_materials", []))
        if not records:
            self.material_info.setText(f"Sin metadatos de material. Mallas en escena: {len(self.scene.geometry)}")
            return
        lines = []
        seen = set()
        for record in records:
            material = record.get("material_name", "Material")
            texture = record.get("texture_path") or record.get("texture_reference") or ""
            key = (material, texture, tuple(record.get("diffuse_color", [])))
            if key in seen:
                continue
            seen.add(key)
            lines.append(material)
            if texture:
                status = "Cargada" if record.get("texture_loaded") else "No encontrada / no compatible"
                lines.append(f"Textura: {Path(texture).name} · {status}")
                if not record.get('texture_loaded'):
                    lines.append(f"Ruta de origen: {record.get('texture_reference', texture)}")
            else:
                lines.append("Textura: sin mapa difuso; usando color del material")
            rgba = record.get("diffuse_color", [1, 1, 1, 1])
            if len(rgba) >= 3:
                lines.append("Color: " + ", ".join(f"{round(float(v) * 255):03d}" for v in rgba[:3]))
            lines.append("")
            if len(seen) >= 8:
                break
        self.material_info.setText("\n".join(lines).strip())
    def _scene_node_selected(self, current, previous):
        self.selected_scene_node = (
            current.data(0, Qt.UserRole) if current else ""
        ) or (current.text(0) if current else "")
        self.selected_bone_label.setText(self.selected_scene_node or "Ningún hueso seleccionado")
        selected_node = next((entry for entry in self.scene_hierarchy if entry.get('stable_id') == self.selected_scene_node or entry.get('name') == self.selected_scene_node), None)
        self._update_material_inspector(selected_node)
        self.viewer.set_selected_mesh_indices((selected_node or {}).get('mesh_indices', []))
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
                f"FBX modificado y verificado.\n\nArchivo: {target}\n"
                f"Mallas: {exported.get('meshes', 0)}\n"
                f"Huesos: {exported.get('bones', 0)}\n"
                f"Pesos: {exported.get('weights', 0)}\n"
                f"Animaciones: {exported.get('animations', 0)}\n"
                f"UV: {exported.get('uv_sets', 0)}"
            )
            QMessageBox.information(self, "Exportación FBX terminada", message)
            self.statusBar().showMessage(f"FBX exportado y reabierto para verificación: {target.name}")
        except Exception as exc:
            QMessageBox.critical(self, "No se pudo exportar el FBX", str(exc))

    def add_selected_bone(self):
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
            self.bones_edit.setPlainText("\n".join(existing))
        if not self.root_bone.text().strip():
            self.root_bone.setText(root_bone)
        self.tabs.setCurrentIndex(1)
        self.statusBar().showMessage(f"Hueso añadido al grupo: {root_bone}")

    def new_project(self):
        self._active_group_index = -1
        self._loaded_curve_key = None
        self.project = Project()
        self.project_file = None
        self.scene = None
        self.scene_info = []
        self.scene_hierarchy = []
        self.group_list.clear()
        self._clear_group_editor()
        self._loaded_curve_key = None
        self.load_curve()
        self._refresh_compare_groups()
        self.tree.clear()
        self.viewer.clear()
        self.model_info.setText("Proyecto nuevo. Importa un GLB, glTF u OBJ para empezar.")
        self.statusBar().showMessage("Proyecto nuevo")

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Abrir proyecto", "", "Kawaii Physics Lab (*.kplab *.json)")
        if path:
            self._open_project_path(path)

    def _open_project_path(self, path):
        try:
            project = Project.load(path)
            self.project = project
            self.project_file = Path(path)
            self.refresh_groups()
            if self.project.model_path and Path(self.project.model_path).exists():
                self._show_model(self.project.model_path)
            else:
                self.model_info.setText("El proyecto no tiene un modelo asignado o el archivo fue movido.\n" +
                                        (self.project.model_path or ""))
            self.statusBar().showMessage(f"Proyecto abierto: {self.project_file}")
        except Exception as exc:
            QMessageBox.critical(self, "No se pudo abrir el proyecto", str(exc))

    def save_project(self):
        self.update_group(silent=True)
        self.update_curve(silent=True)
        if not self.project_file:
            path, _ = QFileDialog.getSaveFileName(self, "Guardar proyecto", "", "Kawaii Lab (*.kplab)")
            if not path:
                return
            if not path.lower().endswith(".kplab"):
                path += ".kplab"
            self.project_file = Path(path)
        try:
            self.project.save(self.project_file, backup_dir=backups_dir())
            self.statusBar().showMessage(f"Proyecto guardado: {self.project_file}")
            QMessageBox.information(self, "Proyecto guardado", f"Guardado correctamente en:\n{self.project_file}")
        except Exception as exc:
            QMessageBox.critical(self, "Error al guardar", str(exc))

    def import_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Importar personaje", "", "Modelos 3D (*.fbx *.glb *.gltf *.obj)"
        )
        if path:
            try:
                self._show_model(path)
            except Exception as exc:
                QMessageBox.critical(self, "Error de importación", str(exc))

    def _show_model(self, path):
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
            self.viewer.add_mesh(geom, color="#c8a99f")
        self.viewer.set_materials_visible(self.materials_toggle.isChecked())
        self.viewer.set_wireframe(self.wireframe_toggle.isChecked())
        self.viewer.set_skeleton(hierarchy, self.project.bone_rotations)
        self.viewer.set_skeleton_visible(self.skeleton_toggle.isChecked())
        self.viewer.set_floor_grid_visible(self.floor_toggle.isChecked())
        self.viewer.set_axes_visible(self.axes_toggle.isChecked())
        self.viewer.reset_camera()
        self.viewer.render()

        total_v = sum(int(x.get("vertices", 0)) for x in info)
        total_f = sum(int(x.get("faces", 0)) for x in info)
        metadata = scene.metadata.get("kpl_fbx", {})
        message = (
            f"Archivo: {actual.name}\nMallas: {len(info)}\nVértices: {total_v:,}\n"
            f"Caras: {total_f:,}\nNodos: {len(hierarchy)}"
        )
        if metadata:
            message += (
                f"\nHuesos: {metadata.get('bone_count', 0)}"
                f"\nPesos de skinning: {metadata.get('weight_count', 0):,}"
                f"\nMateriales: {metadata.get('material_count', 0)}"
                f"\nCanales UV: {metadata.get('uv_sets', 0)}"
                f"\nAnimaciones: {metadata.get('animation_count', 0)}"
            )
            anim_names = [x.get("name", "") for x in metadata.get("animations", [])]
            if anim_names:
                message += "\nClips: " + ", ".join(anim_names[:5])
        else:
            message += "\n\nEl formato importado no expone datos FBX de skinning en este resumen."
        self.model_info.setText(message)
        self._populate_hierarchy(hierarchy)
        self._update_material_inspector(None)
        self.statusBar().showMessage(
            f"Modelo cargado: {actual.name} · {self.viewer.mesh_count} mallas visibles"
        )

    def _populate_hierarchy(self, hierarchy):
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

    def refresh_groups(self, select=0):
        self._active_group_index = -1
        self._loaded_curve_key = None
        self.group_list.blockSignals(True)
        self.group_list.clear()
        for group in self.project.groups:
            self.group_list.addItem(group.name)
        if self.project.groups:
            self.group_list.setCurrentRow(max(0, min(select, len(self.project.groups)-1)))
        else:
            self._clear_group_editor()
        self.group_list.blockSignals(False)
        if self.project.groups:
            self.load_group(self.group_list.currentRow())
        else:
            self.load_curve()
        self._refresh_compare_groups()

    def _clear_group_editor(self):
        self._loading_group = True
        self.group_name.clear()
        self.root_bone.clear()
        self.bones_edit.clear()
        self.exclude_edit.clear()
        self.notes_edit.clear()
        for spin in self.spins.values():
            spin.setValue(0)
        self._loading_group = False

    def add_group(self):
        self.update_group(silent=True)
        self._store_curve_table(self._active_group_index, self._loaded_curve_key)
        name, ok = QInputDialog.getText(self, "Nuevo grupo", "Nombre (ej. Falda, Cabello, Cadera):")
        if ok and name.strip():
            self.project.groups.append(PhysicsGroup(name=name.strip()))
            self.refresh_groups(len(self.project.groups)-1)

    def rename_group(self):
        index = self.group_list.currentRow()
        if index < 0:
            return
        name, ok = QInputDialog.getText(self, "Renombrar grupo", "Nombre:", text=self.project.groups[index].name)
        if ok and name.strip():
            self.update_group(silent=True)
            self.project.groups[index].name = name.strip()
            self.refresh_groups(index)

    def delete_group(self):
        index = self.group_list.currentRow()
        if index < 0:
            return
        self.update_group(silent=True)
        self._store_curve_table(self._active_group_index, self._loaded_curve_key)
        answer = QMessageBox.question(self, "Eliminar grupo", f"¿Eliminar '{self.project.groups[index].name}'?")
        if answer == QMessageBox.Yes:
            del self.project.groups[index]
            self.refresh_groups(min(index, len(self.project.groups)-1))

    @staticmethod
    def _lines(text):
        return [line.strip() for line in text.splitlines() if line.strip()]

    def load_group(self, index):
        if index < 0 or index >= len(self.project.groups):
            self._active_group_index = -1
            return
        if self._active_group_index >= 0 and self._active_group_index != index:
            self._write_group_fields(self._active_group_index)
            self._store_curve_table(self._active_group_index, self._loaded_curve_key)
        elif self._active_group_index == index:
            self._write_group_fields(index)
            self._store_curve_table(index, self._loaded_curve_key)
        group = self.project.groups[index]
        self._active_group_index = index
        self._loading_group = True
        self.group_name.setText(group.name)
        self.root_bone.setText(group.root_bone)
        self.bones_edit.setPlainText("\n".join(group.bones))
        self.exclude_edit.setPlainText("\n".join(group.exclude_bones))
        self.notes_edit.setPlainText(group.notes)
        for key, spin in self.spins.items():
            spin.setValue(float(group.params.get(key, 0)))
        self.axis.setCurrentText(group.params.get("bone_forward_axis", "+X"))
        self.planar.setCurrentText(group.params.get("planar_constraint", "Disabled"))
        self.update_game.setChecked(bool(group.params.get("update_physics_settings_in_game", True)))
        self.reset_missing.setChecked(bool(group.params.get("reset_bone_transform_when_bone_not_found", False)))
        self.wind_enabled.setChecked(bool(group.params.get("wind_enabled", False)))
        self._loading_group = False
        self.load_curve()

    def _write_group_fields(self, index):
        if index < 0 or index >= len(self.project.groups):
            return
        group = self.project.groups[index]
        group.name = self.group_name.text().strip() or "Grupo"
        group.root_bone = self.root_bone.text().strip()
        group.bones = self._lines(self.bones_edit.toPlainText())
        group.exclude_bones = self._lines(self.exclude_edit.toPlainText())
        group.notes = self.notes_edit.toPlainText().strip()
        for key, spin in self.spins.items():
            group.params[key] = spin.value()
        group.params.update({
            "bone_forward_axis": self.axis.currentText(),
            "planar_constraint": self.planar.currentText(),
            "update_physics_settings_in_game": self.update_game.isChecked(),
            "reset_bone_transform_when_bone_not_found": self.reset_missing.isChecked(),
            "wind_enabled": self.wind_enabled.isChecked(),
        })
        if index < self.group_list.count():
            self.group_list.blockSignals(True)
            self.group_list.item(index).setText(group.name)
            self.group_list.blockSignals(False)
        if hasattr(self, "compare_a") and index < self.compare_a.count():
            self.compare_a.setItemText(index, group.name)
            self.compare_b.setItemText(index, group.name)

    def update_group(self, silent=False):
        if self._loading_group:
            return
        index = self.group_list.currentRow()
        if index < 0 or index >= len(self.project.groups):
            return
        self._write_group_fields(index)
        self._active_group_index = index
        if not silent:
            self.statusBar().showMessage(f"Grupo actualizado: {self.project.groups[index].name}")

    def _load_presets(self):
        self.presets.clear()
        self.preset_data = {}
        root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
        preset_dir = root / "presets"
        if not preset_dir.exists():
            preset_dir = Path(__file__).resolve().parent.parent / "presets"
        for file in sorted(preset_dir.glob("*.json")):
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
                name = data.get("name", file.stem)
                self.preset_data[name] = data
                self.presets.addItem(name)
            except Exception:
                continue

    def apply_preset(self):
        index = self.group_list.currentRow()
        item = self.presets.currentItem()
        if index < 0 or not item:
            QMessageBox.information(self, "Selecciona un grupo", "Primero crea o selecciona un grupo de físicas.")
            return
        self.update_group(silent=True)
        data = self.preset_data[item.text()]
        group = self.project.groups[index]
        params = dict(data.get("params", {}))
        if "radius" in params and "collision_radius" not in params:
            params["collision_radius"] = params.pop("radius")
        if "reset_bone_transform_when_bone_lost" in params:
            params["reset_bone_transform_when_bone_not_found"] = params.pop("reset_bone_transform_when_bone_lost")
        group.params.update(params)
        self.load_group(index)
        self.statusBar().showMessage(f"Preset aplicado: {item.text()}")

    def _current_curve_key(self):
        return self.curve_selector.currentData()

    def _store_curve_table(self, group_index, key):
        if group_index < 0 or group_index >= len(self.project.groups) or not key:
            return
        try:
            self.project.groups[group_index].curves[key] = self._read_curve_table()
        except Exception:
            pass

    def load_curve(self, *_):
        if not hasattr(self, "curve_table"):
            return
        index = self.group_list.currentRow()
        key = self._current_curve_key()
        previous_key = self._loaded_curve_key
        if previous_key and previous_key != key and self._active_group_index >= 0:
            self._store_curve_table(self._active_group_index, previous_key)
        self._loaded_curve_key = key
        if index < 0 or index >= len(self.project.groups) or not key:
            points = [{"x": 0, "y": 1}, {"x": 1, "y": 1}]
        else:
            self.update_group(silent=True)
            points = self.project.groups[index].curves.get(key, [{"x": 0, "y": 1}, {"x": 1, "y": 1}])
        self.curve_table.blockSignals(True)
        self.curve_table.setRowCount(len(points))
        for row, point in enumerate(points):
            self.curve_table.setItem(row, 0, QTableWidgetItem(str(float(point["x"]))))
            self.curve_table.setItem(row, 1, QTableWidgetItem(str(float(point["y"]))))
        self.curve_table.blockSignals(False)
        self.curve_canvas.set_points(points)

    def _read_curve_table(self):
        points = []
        for row in range(self.curve_table.rowCount()):
            x_item = self.curve_table.item(row, 0)
            y_item = self.curve_table.item(row, 1)
            if not x_item or not y_item:
                continue
            x, y = float(x_item.text()), float(y_item.text())
            if not 0 <= x <= 1 or not 0 <= y <= 1:
                raise ValueError("Los valores X e Y deben estar entre 0 y 1.")
            points.append({"x": x, "y": y})
        if len(points) < 2:
            raise ValueError("Cada curva necesita al menos dos puntos.")
        points.sort(key=lambda p: p["x"])
        if any(abs(a["x"]-b["x"]) < 1e-9 for a, b in zip(points, points[1:])):
            raise ValueError("No puede haber dos puntos con la misma posición X.")
        return points

    def _curve_table_changed(self, *_):
        try:
            self.curve_canvas.set_points(self._read_curve_table())
        except Exception:
            pass

    def add_curve_point(self):
        row = self.curve_table.rowCount()
        self.curve_table.insertRow(row)
        self.curve_table.setItem(row, 0, QTableWidgetItem("0.500"))
        self.curve_table.setItem(row, 1, QTableWidgetItem("1.000"))

    def remove_curve_point(self):
        rows = sorted({item.row() for item in self.curve_table.selectedItems()}, reverse=True)
        for row in rows:
            self.curve_table.removeRow(row)

    def update_curve(self, silent=False):
        index = self.group_list.currentRow()
        if index < 0:
            if not silent:
                QMessageBox.information(self, "Sin grupo", "Crea o selecciona un grupo primero.")
            return
        try:
            points = self._read_curve_table()
            key = self._current_curve_key()
            self.project.groups[index].curves[key] = points
            if not silent:
                self.statusBar().showMessage(f"Curva guardada: {CURVE_LABELS[key]}")
        except Exception as exc:
            if not silent:
                QMessageBox.warning(self, "Curva no válida", str(exc))

    def _base_chain(self):
        count = self.sim_segments.value()
        return np.asarray([[0.12 * i, 0.0, -0.55 * i] for i in range(count + 1)], dtype=float)

    def _draw_preview_chain(self, points):
        if self.sim_viewer is None:
            return
        self.sim_viewer.clear()
        base = self._base_chain()
        self.sim_viewer.add_line(base, color="#737b8e", width=3)
        if points is not None:
            self.sim_viewer.add_line(points, color="#d49aa0", width=5)
            self.sim_viewer.add_points(points, color="#f3e9da", point_size=12)
        self.sim_viewer.add_points(base, color="#9aa3b7", point_size=7)
        self.sim_viewer.add_axes()
        self.sim_viewer.reset_camera()
        self.sim_viewer.render()

    def reset_preview(self):
        self._draw_preview_chain(None)

    def run_preview(self):
        self.update_group(silent=True)
        index = self.group_list.currentRow()
        if index < 0:
            QMessageBox.information(self, "Sin grupo", "Crea un grupo y configura sus parámetros primero.")
            return
        group = self.project.groups[index]
        params = group.params
        base = self._base_chain()
        gravity_scale = float(params.get("gravity_scale", 1.0))
        wind = (3.0 * float(params.get("wind_scale", 0.0)), 0.0, 0.0) if params.get("wind_enabled") else (0, 0, 0)
        try:
            normalized_positions = np.linspace(0.0, 1.0, len(base))
            damping_curve = group.curves.get("damping", [{"x": 0, "y": 1}, {"x": 1, "y": 1}])
            stiffness_curve = group.curves.get("stiffness", [{"x": 0, "y": 1}, {"x": 1, "y": 1}])
            damping_values = [float(params.get("damping", 0.15)) * evaluate_curve(damping_curve, x)
                              for x in normalized_positions]
            stiffness_values = [float(params.get("stiffness", 0.08)) * evaluate_curve(stiffness_curve, x)
                                for x in normalized_positions]
            result = simulate_chain(
                base,
                damping=damping_values,
                stiffness=stiffness_values,
                gravity=(0.0, 0.0, -9.81 * gravity_scale),
                wind=wind,
                steps=self.sim_steps.value(),
                planar_constraint=params.get("planar_constraint", "Disabled"),
            )
            self._draw_preview_chain(result)
            self.statusBar().showMessage("Previsualización calculada · solver simplificado, no idéntico al plugin")
        except Exception as exc:
            QMessageBox.critical(self, "Error de simulación", str(exc))

    def export_profile(self):
        self.update_group(silent=True)
        self.update_curve(silent=True)
        path, _ = QFileDialog.getSaveFileName(self, "Exportar perfil universal", "", "JSON (*.json)")
        if path:
            try:
                export_universal(self.project, path)
                QMessageBox.information(self, "Exportación terminada", "Perfil auxiliar JSON generado.\nNo es un asset nativo de Unreal.")
            except Exception as exc:
                QMessageBox.critical(self, "Error de exportación", str(exc))

    def export_unreal(self):
        """Genera un paquete de configuración para el plugin Kawaii Physics de Unreal."""
        self.update_group(silent=True)
        self.update_curve(silent=True)
        labels = [profile.label for profile in PROFILES.values()]
        choice, ok = QInputDialog.getItem(
            self, "Exportar a Unreal Engine", "Versión del plugin Kawaii Physics:", labels, 0, False
        )
        if not ok:
            return
        profile_id = next(pid for pid, profile in PROFILES.items() if profile.label == choice)
        folder = QFileDialog.getExistingDirectory(self, "Carpeta de salida")
        if not folder:
            return
        anim_blueprint = ""
        if PROFILES[profile_id].python_apply:
            anim_blueprint, _ = QInputDialog.getText(
                self, "AnimBlueprint (opcional)", "Ruta del AnimBlueprint en Unreal:"
            )
        try:
            files = export_unreal_package(
                self.project, folder, profile_id, anim_bp_path=(anim_blueprint or "").strip()
            )
        except ExportError as exc:
            QMessageBox.warning(self, "No se puede exportar", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Error de exportación", str(exc))
            return
        names = "\n".join(f"- {path.name}" for path in files.values())
        QMessageBox.information(
            self,
            "Paquete para Unreal generado",
            "Archivos creados:\n" + names
            + "\n\nEl script no se ha ejecutado dentro de Unreal. Consulta la guía incluida.",
        )
        self.statusBar().showMessage(f"Paquete de Unreal generado en {folder}")

    def export_report_file(self):
        self.update_group(silent=True)
        self.update_curve(silent=True)
        path, _ = QFileDialog.getSaveFileName(self, "Guardar informe", "", "Markdown (*.md)")
        if path:
            try:
                export_report(self.project, path)
                QMessageBox.information(self, "Informe generado", f"Guardado en:\n{path}")
            except Exception as exc:
                QMessageBox.critical(self, "Error", str(exc))

    def closeEvent(self, event):
        for widget in (self.viewer, self.sim_viewer):
            if widget is not None:
                try:
                    widget.close()
                except Exception:
                    pass
        event.accept()


def main():
    app = QApplication(sys.argv)
    initial_file = None
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith((".kplab", ".json")):
        initial_file = sys.argv[1]
    window = MainWindow(initial_file)
    window.show()
    sys.exit(app.exec())
