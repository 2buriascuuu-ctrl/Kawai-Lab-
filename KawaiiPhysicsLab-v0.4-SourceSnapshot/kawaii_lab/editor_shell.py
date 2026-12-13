"""Persistent Unreal-style editor shell for Kawaii Physics Lab.

This module rearranges existing widgets; it does not replace import, model,
simulation or export implementations. It connects the existing viewport to
FBX clip evaluation and CPU skinning while preserving the original workspaces.
"""
from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QSettings, QByteArray
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDockWidget, QDoubleSpinBox, QFileDialog,
    QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QInputDialog,
    QPushButton, QScrollArea, QSlider, QSpinBox, QPlainTextEdit, QToolBar, QVBoxLayout,
    QWidget, QTabWidget, QListWidget,
)
from PySide6.QtCore import QTimer

from kawaii_lab.animation import (
    AnimationClip,
    load_animation_clips,
    sample_clip_local_transforms,
    retarget_clip_to_rig,
)
from kawaii_lab.skin_loader import load_skinned_meshes
from kawaii_lab.skinning import compute_global_transforms, skin_vertices
from kawaii_lab.physics_preview import collect_chain_bones, simulate_character_chain


def _make_dock(window, title: str, object_name: str, area):
    dock = QDockWidget(title, window)
    dock.setObjectName(object_name)
    dock.setAllowedAreas(
        Qt.DockWidgetArea.LeftDockWidgetArea
        | Qt.DockWidgetArea.RightDockWidgetArea
        | Qt.DockWidgetArea.BottomDockWidgetArea
    )
    dock.setFeatures(
        QDockWidget.DockWidgetFeature.DockWidgetMovable
        | QDockWidget.DockWidgetFeature.DockWidgetFloatable
        | QDockWidget.DockWidgetFeature.DockWidgetClosable
    )
    window.addDockWidget(area, dock)
    return dock


def _install_project_toolbar(window) -> None:
    """Provide concise project actions and discoverable application menus."""
    toolbar = QToolBar("Proyecto", window)
    toolbar.setObjectName("kplProjectToolbar")
    toolbar.setMovable(False)
    toolbar.setFloatable(False)

    logo_path = Path(__file__).resolve().parent / "assets" / "kpl_logo.svg"
    logo_icon = QIcon(str(logo_path))
    brand = QLabel(toolbar)
    brand.setObjectName("kplBrandLogo")
    if not logo_icon.isNull():
        brand.setPixmap(logo_icon.pixmap(184, 44))
    else:
        brand.setText("KAWAII PHYSICS LAB")
    brand.setToolTip("Kawaii Physics Lab")
    toolbar.addWidget(brand)
    toolbar.addSeparator()

    def resolve_action(method_name):
        callback = getattr(window, method_name, None)
        if callable(callback):
            return callback
        elif method_name == "save_project_as":
            return window.save_project
        elif method_name == "import_animation_action":
            return lambda _checked=False: (
                getattr(window, "kpl_animation_import_button", None).click()
                if getattr(window, "kpl_animation_import_button", None) is not None
                else None
            )
        raise RuntimeError(f"Falta la acción principal de proyecto: {method_name}")

    def add_toolbar_action(caption, method_name):
        action = toolbar.addAction(caption)
        action.triggered.connect(lambda _checked=False, fn=resolve_action(method_name): fn())

    for caption, method_name in (
        ("Nuevo", "new_project"),
        ("Abrir", "open_project"),
        ("Guardar", "save_project"),
        ("Importar FBX", "import_model"),
    ):
        add_toolbar_action(caption, method_name)

    window.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
    window.kpl_project_toolbar = toolbar
    window.kpl_brand_logo = brand

    start_menu = window.menuBar().addMenu("Inicio")
    for caption, method_name in (
        ("Nuevo proyecto", "new_project"),
        ("Abrir proyecto…", "open_project"),
        ("Guardar", "save_project"),
        ("Guardar como…", "save_project_as"),
        ("Importar personaje FBX…", "import_model"),
        ("Exportar perfil…", "export_profile"),
        ("Exportar a Unreal…", "export_unreal"),
    ):
        action = start_menu.addAction(caption)
        action.triggered.connect(
            lambda _checked=False, fn=resolve_action(method_name): fn()
        )
    start_menu.addSeparator()
    start_menu.addAction("Salir", window.close)

    animation_menu = window.menuBar().addMenu("Animación")
    for caption, method_name in (
        ("Importar clip FBX…", "import_animation_action"),
    ):
        action = animation_menu.addAction(caption)
        action.triggered.connect(
            lambda _checked=False, fn=resolve_action(method_name): fn()
        )
    animation_menu.addSeparator()
    for caption, object_name in (
        ("Reproducir / pausar", "kpl_animation_play_button"),
        ("Detener", "kpl_animation_stop_button"),
        ("Fotograma anterior", "kpl_animation_previous_button"),
        ("Fotograma siguiente", "kpl_animation_next_button"),
    ):
        action = animation_menu.addAction(caption)
        action.triggered.connect(
            lambda _checked=False, name=object_name:
            getattr(window, name, None).click()
            if getattr(window, name, None) is not None else None
        )

    help_menu = window.menuBar().addMenu("Ayuda")
    about = help_menu.addAction("Acerca de Kawaii Physics Lab")

    def show_about():
        version_file = Path(__file__).resolve().parents[1] / "VERSION"
        version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else "0.4.3"
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.about(
            window,
            "Acerca de Kawaii Physics Lab",
            f"<h3>Kawaii Physics Lab {version}</h3>"
            "<p>Editor de escritorio para inspección de personajes, "
            "animación y preparación de físicas secundarias.</p>"
            "<p>La simulación es una previsualización y la exportación a "
            "Unreal requiere integración manual. No se generan archivos "
            "uasset ni mods instalables.</p>",
        )

    about.triggered.connect(show_about)
    window.kpl_about_action = about


def _populate_outliner(window, dock: QDockWidget) -> None:
    host = QWidget(dock)
    layout = QVBoxLayout(host)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(7)

    search = QLineEdit(host)
    search.setObjectName("kplOutlinerSearch")
    search.setPlaceholderText("Buscar malla o hueso…")
    layout.addWidget(search)

    filter_box = QComboBox(host)
    filter_box.setObjectName("kplOutlinerFilter")
    filter_box.addItems(["Todos", "Mallas", "Huesos"])
    layout.addWidget(filter_box)

    tree = getattr(window, "tree", None)
    if tree is None:
        raise RuntimeError("La ventana no expone el árbol de escena esperado.")
    tree.setMinimumWidth(220)
    tree.setAlternatingRowColors(True)
    layout.addWidget(tree, 1)

    add_bone = getattr(window, "add_bone_button", None)
    if add_bone is not None:
        add_bone.setText("Crear grupo / añadir hueso")
        layout.addWidget(add_bone)

    model_info = getattr(window, "model_info", None)
    if model_info is not None:
        model_info.setWordWrap(True)
        model_info.setFrameShape(QFrame.Shape.StyledPanel)
        model_info.setMaximumHeight(125)
        layout.addWidget(model_info)

    def apply_filter(*_args):
        needle = search.text().strip().casefold()
        kind = filter_box.currentText()

        def visit(item):
            label = item.text(0).casefold()
            type_label = item.text(1).casefold() if tree.columnCount() > 1 else ""
            type_matches = (
                kind == "Todos"
                or (kind == "Mallas" and ("malla" in type_label or "mesh" in type_label))
                or (kind == "Huesos" and ("hueso" in type_label or "bone" in type_label))
            )
            own_matches = (not needle or needle in label) and type_matches
            descendant_matches = False
            for index in range(item.childCount()):
                descendant_matches = visit(item.child(index)) or descendant_matches
            visible = own_matches or descendant_matches
            item.setHidden(not visible)
            return visible

        for index in range(tree.topLevelItemCount()):
            visit(tree.topLevelItem(index))

    search.textChanged.connect(apply_filter)
    filter_box.currentTextChanged.connect(apply_filter)
    dock.setWidget(host)
    window.kpl_outliner_search = search
    window.kpl_outliner_filter = filter_box


def _global_physics_defaults(window):
    defaults = {
        "damping": 0.1,
        "stiffness": 0.05,
        "world_damping_location": 0.8,
        "world_damping_rotation": 0.8,
        "collision_radius": 3.0,
        "limit_angle": 0.0,
        "gravity_x": 0.0,
        "gravity_y": 0.0,
        "gravity_z": 0.0,
        "wind_enabled": False,
        "wind_scale": 1.0,
    }
    defaults.update(dict(getattr(window.project, "global_physics", {}) or {}))
    return defaults


def _effective_chain_params(window, group):
    effective = _global_physics_defaults(window)
    override_keys = set(getattr(group, "override_keys", []) or [])
    effective.update({
        key: value
        for key, value in dict(getattr(group, "params", {}) or {}).items()
        if key in override_keys
    })
    return effective


def _populate_details(window, dock: QDockWidget) -> None:
    scroll = QScrollArea(dock)
    scroll.setWidgetResizable(True)
    host = QWidget(scroll)
    layout = QVBoxLayout(host)
    layout.setContentsMargins(10, 10, 10, 10)
    layout.setSpacing(9)

    heading = QLabel("Inspector de personaje")
    heading.setObjectName("kplPanelHeading")
    layout.addWidget(heading)

    chain_heading = QLabel("Cadenas de físicas")
    chain_heading.setObjectName("kplPanelHeading")
    layout.addWidget(chain_heading)
    chain_selector = QListWidget(host)
    chain_selector.setObjectName("kplDetailsChainList")
    chain_selector.setMaximumHeight(150)
    layout.addWidget(chain_selector)

    chain_actions = QHBoxLayout()
    create_chain = QPushButton("Crear", host)
    duplicate_chain = QPushButton("Duplicar", host)
    delete_chain = QPushButton("Eliminar", host)
    chain_actions.addWidget(create_chain)
    chain_actions.addWidget(duplicate_chain)
    chain_actions.addWidget(delete_chain)
    layout.addLayout(chain_actions)

    chain_editor = QGroupBox("Cadena seleccionada", host)
    chain_form = QFormLayout(chain_editor)
    chain_name = QLineEdit(chain_editor)
    root_bone = QLineEdit(chain_editor)
    bones_edit = QPlainTextEdit(chain_editor)
    bones_edit.setMaximumHeight(70)
    excludes_edit = QPlainTextEdit(chain_editor)
    excludes_edit.setMaximumHeight(55)
    include_descendants = QCheckBox("Incluir descendientes", chain_editor)
    include_descendants.setChecked(True)
    chain_form.addRow("Nombre", chain_name)
    chain_form.addRow("Root bone", root_bone)
    chain_form.addRow("Huesos", bones_edit)
    chain_form.addRow("Excluidos", excludes_edit)
    chain_form.addRow(include_descendants)
    layout.addWidget(chain_editor)

    global_editor = QGroupBox("Parámetros globales", host)
    global_editor.setObjectName("kplGlobalPhysicsGroup")
    global_form = QFormLayout(global_editor)
    global_spins = {}
    for key, label, maximum, step in (
        ("damping", "Damping", 1.0, 0.01),
        ("stiffness", "Stiffness", 1.0, 0.01),
        ("world_damping_location", "Damping mundial posición", 1.0, 0.01),
        ("world_damping_rotation", "Damping mundial rotación", 1.0, 0.01),
        ("collision_radius", "Radio de colisión", 100.0, 0.1),
        ("limit_angle", "Límite angular", 360.0, 1.0),
    ):
        spin = QDoubleSpinBox(global_editor)
        spin.setRange(0.0, maximum)
        spin.setDecimals(3)
        spin.setSingleStep(step)
        global_form.addRow(label, spin)
        global_spins[key] = spin
    restore_defaults = QPushButton("Restaurar defaults del plugin", global_editor)
    global_form.addRow(restore_defaults)
    layout.insertWidget(1, global_editor)

    chain_params_editor = QGroupBox("Overrides de la cadena", host)
    chain_params_form = QFormLayout(chain_params_editor)
    chain_param_controls = {}
    for key, label, maximum, step in (
        ("damping", "Damping", 1.0, 0.01),
        ("stiffness", "Stiffness", 1.0, 0.01),
        ("world_damping_location", "Damping mundial posición", 1.0, 0.01),
        ("world_damping_rotation", "Damping mundial rotación", 1.0, 0.01),
        ("collision_radius", "Radio de colisión", 100.0, 0.1),
        ("limit_angle", "Límite angular", 360.0, 1.0),
    ):
        row = QWidget(chain_params_editor)
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        override = QCheckBox("Override", row)
        spin = QDoubleSpinBox(row)
        spin.setRange(0.0, maximum)
        spin.setDecimals(3)
        spin.setSingleStep(step)
        row_layout.addWidget(override)
        row_layout.addWidget(spin, 1)
        chain_params_form.addRow(label, row)
        chain_param_controls[key] = (override, spin)
    reset_overrides = QPushButton("Restablecer todos los overrides", chain_params_editor)
    chain_params_form.addRow(reset_overrides)
    layout.addWidget(chain_params_editor)

    preset_editor = QGroupBox("Presets", host)
    preset_form = QFormLayout(preset_editor)
    preset_selector = QComboBox(preset_editor)
    preset_form.addRow("Preset", preset_selector)
    preset_actions = QHBoxLayout()
    save_preset = QPushButton("Guardar", preset_editor)
    load_preset = QPushButton("Aplicar", preset_editor)
    duplicate_preset = QPushButton("Duplicar", preset_editor)
    delete_preset = QPushButton("Eliminar", preset_editor)
    for button in (save_preset, load_preset, duplicate_preset, delete_preset):
        preset_actions.addWidget(button)
    preset_form.addRow(preset_actions)
    layout.addWidget(preset_editor)

    window.kpl_details_chain_selector = chain_selector
    window.kpl_details_scroll = scroll
    window.kpl_details_global_editor = global_editor
    window.kpl_details_global_spins = global_spins
    window.kpl_details_chain_name = chain_name
    window.kpl_details_root_bone = root_bone
    window.kpl_details_bones = bones_edit
    window.kpl_details_excludes = excludes_edit
    window.kpl_details_include_descendants = include_descendants
    window.kpl_details_global_spins = global_spins
    window.kpl_details_chain_param_controls = chain_param_controls
    window.kpl_details_preset_selector = preset_selector

    defaults = _global_physics_defaults(window)
    for key, spin in global_spins.items():
        spin.blockSignals(True)
        spin.setValue(float(defaults.get(key, 0.0)))
        spin.blockSignals(False)

    def save_global(*_args):
        window.project.global_physics = {
            key: float(spin.value()) for key, spin in global_spins.items()
        }
        for row in range(chain_selector.count()):
            if row == chain_selector.currentRow():
                _select_details_chain(window, row)

    for spin in global_spins.values():
        spin.valueChanged.connect(save_global)
    def restore_plugin_defaults(*_args):
        plugin_defaults = {
            "damping": 0.1,
            "stiffness": 0.05,
            "world_damping_location": 0.8,
            "world_damping_rotation": 0.8,
            "collision_radius": 3.0,
            "limit_angle": 0.0,
        }
        window.project.global_physics = dict(plugin_defaults)
        for key, spin in global_spins.items():
            spin.blockSignals(True)
            spin.setValue(float(plugin_defaults.get(key, 0.0)))
            spin.blockSignals(False)
    restore_defaults.clicked.connect(restore_plugin_defaults)

    chain_selector.currentRowChanged.connect(
        lambda row: _select_details_chain(window, row)
    )
    create_chain.clicked.connect(lambda: _create_details_chain(window))
    duplicate_chain.clicked.connect(lambda: _duplicate_details_chain(window))
    delete_chain.clicked.connect(lambda: _delete_details_chain(window))
    chain_name.textChanged.connect(lambda _value: _save_details_chain(window))
    root_bone.textChanged.connect(lambda _value: _save_details_chain(window))
    bones_edit.textChanged.connect(lambda: _save_details_chain(window))
    excludes_edit.textChanged.connect(lambda: _save_details_chain(window))
    include_descendants.toggled.connect(lambda _value: _save_details_chain(window))
    for override, spin in chain_param_controls.values():
        override.toggled.connect(
            lambda enabled, current_override=override, spin=spin:
            (spin.setEnabled(enabled), _save_details_chain(window))
        )
        spin.valueChanged.connect(lambda _value: _save_details_chain(window))
    reset_overrides.clicked.connect(lambda: _reset_details_overrides(window))
    save_preset.clicked.connect(lambda: _save_details_preset(window))
    load_preset.clicked.connect(lambda: _load_details_preset(window))
    duplicate_preset.clicked.connect(lambda: _duplicate_details_preset(window))
    delete_preset.clicked.connect(lambda: _delete_details_preset(window))
    _refresh_details_presets(window)
    _refresh_details_chains(window)

    material_info = getattr(window, "material_info", None)
    if material_info is not None:
        material_info.setWordWrap(True)
        layout.addWidget(QLabel("Materiales y texturas"))
        layout.addWidget(material_info)

    layout.addWidget(QLabel("Hueso seleccionado"))
    selected_label = getattr(window, "selected_bone_label", None)
    if selected_label is not None:
        selected_label.setWordWrap(True)
        layout.addWidget(selected_label)

    spins = getattr(window, "bone_rotation_spins", {})
    if spins:
        form = QFormLayout()
        for axis in ("X", "Y", "Z"):
            spin = spins.get(axis)
            if spin is not None:
                form.addRow(f"Rotación {axis}", spin)
        layout.addLayout(form)

        apply_button = QPushButton("Aplicar transformación", host)
        apply_button.clicked.connect(window.apply_bone_rotation)
        layout.addWidget(apply_button)

        reset_button = QPushButton("Restablecer hueso", host)
        reset_button.clicked.connect(window.reset_bone_rotation)
        layout.addWidget(reset_button)

        export_button = QPushButton("Exportar FBX modificado…", host)
        export_button.clicked.connect(window.export_fbx)
        layout.addWidget(export_button)

    note = QLabel(
        "Los parámetros globales y por cadena se editan aquí. Abre Herramientas "
        "para animación, simulación, curvas, presets y colisiones."
    )
    note.setWordWrap(True)
    note.setObjectName("kplInspectorNote")
    layout.addWidget(note)
    layout.addStretch(1)

    scroll.setWidget(host)
    dock.setWidget(scroll)


def _build_viewport_central(window, viewer):
    host = QWidget(window)
    layout = QVBoxLayout(host)
    layout.setContentsMargins(4, 4, 4, 4)
    layout.setSpacing(4)

    toolbar = QHBoxLayout()
    toolbar.addWidget(QLabel("VIEWPORT 3D"))
    toolbar.addStretch(1)

    for attribute in (
        "materials_toggle", "wireframe_toggle", "skeleton_toggle",
        "floor_toggle", "axes_toggle",
    ):
        control = getattr(window, attribute, None)
        if control is not None:
            help_text = {
                "materials_toggle": "Mostrar el color de material disponible.",
                "wireframe_toggle": "Mostrar las aristas de la malla.",
                "skeleton_toggle": "Superponer los huesos sobre el personaje.",
                "floor_toggle": "Mostrar u ocultar la cuadrícula del suelo.",
                "axes_toggle": "Mostrar u ocultar los ejes XYZ.",
            }.get(attribute)
            if help_text:
                control.setToolTip(help_text)
            toolbar.addWidget(control)

    view_label = QLabel("Vista", host)
    toolbar.addWidget(view_label)
    camera_selector = QComboBox(host)
    camera_selector.setObjectName("kplCameraSelector")
    camera_selector.setToolTip("Elige una orientación de cámara predefinida.")
    for caption, view_name in (
        ("3/4", "three_quarter"), ("Frente", "front"), ("Lado", "side"),
        ("Atrás", "rear"), ("Superior", "top"),
    ):
        camera_selector.addItem(caption, view_name)
    camera_selector.currentIndexChanged.connect(
        lambda index: viewer.set_camera_view(camera_selector.itemData(index))
        if index >= 0 else None
    )
    camera_selector.setCurrentIndex(0)
    toolbar.addWidget(camera_selector)
    window.kpl_camera_selector = camera_selector

    focus = QPushButton("Enfocar modelo", host)
    focus.setToolTip("Encuadra el personaje completo en el visor.")
    focus.clicked.connect(viewer.reset_camera)
    toolbar.addWidget(focus)
    window.kpl_focus_model_button = focus

    layout.addLayout(toolbar)
    viewer.setParent(host)
    viewer.setMinimumSize(260, 140)
    layout.addWidget(viewer, 1)
    navigation_hint = QLabel(
        "Orbitar: arrastrar · Desplazar: botón derecho + arrastrar · Zoom: rueda",
        host,
    )
    navigation_hint.setObjectName("kplViewportNavigationHint")
    navigation_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(navigation_hint)
    empty_hint = QLabel(
        "Importa un modelo FBX para comenzar. La malla se mostrará aunque el "
        "archivo no tenga materiales; las texturas disponibles se previsualizan "
        "según el soporte de importación.",
        host,
    )
    empty_hint.setObjectName("kplViewportEmptyHint")
    empty_hint.setWordWrap(True)
    empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
    empty_hint.setVisible(viewer.mesh_count == 0)
    layout.addWidget(empty_hint)
    window.kpl_viewport = viewer
    window.kpl_viewport_empty_hint = empty_hint
    return host


def _populate_timeline(window, dock: QDockWidget, workspaces: QTabWidget) -> None:
    for index in reversed(range(workspaces.count())):
        if "personaje 3d" in workspaces.tabText(index).casefold():
            obsolete_page = workspaces.widget(index)
            workspaces.removeTab(index)
            obsolete_page.setParent(None)
            obsolete_page.deleteLater()

    for index in range(workspaces.count()):
        page = workspaces.widget(index)
        title = workspaces.tabText(index)
        if isinstance(page, QScrollArea):
            continue
        scroll = QScrollArea(workspaces)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        workspaces.removeTab(index)
        scroll.setWidget(page)
        workspaces.insertTab(index, scroll, title)

    host = QWidget(dock)
    layout = QVBoxLayout(host)
    layout.setContentsMargins(8, 6, 8, 6)
    layout.setSpacing(6)

    timeline_row = QHBoxLayout()
    title = QLabel("TIMELINE")
    title.setObjectName("kplTimelineTitle")
    timeline_row.addWidget(title)

    status = QLabel("Importa un clip FBX compatible para habilitar el reproductor.")
    status.setObjectName("kplTimelineStatus")
    timeline_row.addWidget(status)
    timeline_row.addStretch(1)

    clip_selector = QComboBox(host)
    clip_selector.setObjectName("kplAnimationClipSelector")
    clip_selector.setMinimumWidth(210)
    clip_selector.setEnabled(False)
    timeline_row.addWidget(clip_selector)
    import_clip = QPushButton("Importar clip…", host)
    import_clip.setObjectName("kplImportAnimation")
    timeline_row.addWidget(import_clip)

    speed = QDoubleSpinBox(host)
    speed.setObjectName("kplAnimationSpeed")
    speed.setRange(0.1, 3.0)
    speed.setSingleStep(0.1)
    speed.setValue(1.0)
    speed.setSuffix("×")
    speed.setToolTip("Velocidad de reproducción.")
    timeline_row.addWidget(speed)

    previous = QPushButton("|◀", host)
    previous.setObjectName("kplAnimationPreviousFrame")
    play = QPushButton("▶", host)
    play.setObjectName("kplAnimationPlayPause")
    stop = QPushButton("■", host)
    stop.setObjectName("kplAnimationStop")
    next_frame = QPushButton("▶|", host)
    next_frame.setObjectName("kplAnimationNextFrame")
    loop = QCheckBox("Bucle", host)
    loop.setObjectName("kplAnimationLoop")
    loop.setChecked(True)
    physics = QCheckBox("Simular física", host)
    physics.setObjectName("kplPhysicsEnabled")
    physics_reset = QPushButton("Reset física", host)
    physics_reset.setObjectName("kplPhysicsReset")
    for control in (previous, play, stop, next_frame, loop, physics, physics_reset):
        timeline_row.addWidget(control)
    for control in (previous, play, stop, next_frame):
        control.setEnabled(False)

    layout.addLayout(timeline_row)

    frame_slider = QSlider(Qt.Orientation.Horizontal, host)
    frame_slider.setObjectName("kplAnimationFrameSlider")
    frame_slider.setRange(0, 0)
    frame_slider.setEnabled(False)
    frame_slider.setToolTip("Arrastra para evaluar una pose exacta del clip.")
    layout.addWidget(frame_slider)

    frame_label = QLabel("Fotograma: —", host)
    frame_label.setObjectName("kplAnimationFrameLabel")
    layout.addWidget(frame_label)

    dock.setWidget(host)
    dock.setMinimumHeight(130)
    window.kpl_timeline_slider = frame_slider
    window.kpl_timeline_status = status
    window.kpl_animation_clip_selector = clip_selector
    window.kpl_animation_import_button = import_clip
    window.kpl_animation_speed = speed
    window.kpl_animation_play_button = play
    window.kpl_animation_stop_button = stop
    window.kpl_animation_previous_button = previous
    window.kpl_animation_next_button = next_frame
    window.kpl_animation_loop = loop
    window.kpl_physics_enabled = physics
    window.kpl_physics_reset_button = physics_reset
    window.kpl_physics_cache = {}
    window.kpl_animation_frame_label = frame_label
    window.kpl_animation_frame_rate = 30
    window.kpl_animation_current_frame = 0
    window.kpl_animation_playback_time = 0.0
    window.kpl_animation_clips = []
    window.kpl_skinned_meshes = []
    window.kpl_animation_timer = QTimer(window)
    window.kpl_animation_timer.setInterval(16)
    window.kpl_animation_timer.timeout.connect(lambda: _advance_animation(window))
    clip_selector.currentIndexChanged.connect(
        lambda index: _select_animation_clip(window, index)
    )
    import_clip.clicked.connect(lambda: _import_animation_clip(window))
    frame_slider.valueChanged.connect(
        lambda frame: _evaluate_animation_frame(window, frame)
    )
    previous.clicked.connect(
        lambda: frame_slider.setValue(max(0, frame_slider.value() - 1))
    )
    next_frame.clicked.connect(
        lambda: frame_slider.setValue(min(frame_slider.maximum(), frame_slider.value() + 1))
    )
    play.clicked.connect(lambda: _toggle_animation_playback(window))
    stop.clicked.connect(lambda: _stop_animation_playback(window))
    physics_reset.clicked.connect(lambda: _reset_character_physics(window))


def _current_clip(window):
    index = window.kpl_animation_clip_selector.currentIndex()
    if index < 0 or index >= len(window.kpl_animation_clips):
        return None
    return window.kpl_animation_clips[index]


def _set_animation_clips(window, clips):
    window.kpl_animation_timer.stop()
    window.kpl_animation_clips = list(clips)
    selector = window.kpl_animation_clip_selector
    selector.blockSignals(True)
    selector.clear()
    for clip in window.kpl_animation_clips:
        source = clip.source_path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        label = f"{clip.name} · {source}" if source else clip.name
        selector.addItem(label)
    selector.blockSignals(False)
    enabled = bool(window.kpl_animation_clips)
    for button_name in (
        "kpl_animation_play_button",
        "kpl_animation_stop_button",
        "kpl_animation_previous_button",
        "kpl_animation_next_button",
    ):
        button = getattr(window, button_name, None)
        if button is not None:
            button.setEnabled(enabled)
    selector.setEnabled(enabled)
    window.kpl_timeline_slider.setEnabled(enabled)
    if enabled:
        _select_animation_clip(window, 0)
    else:
        window.kpl_timeline_slider.setRange(0, 0)
        window.kpl_animation_frame_label.setText("Fotograma: —")
        window.kpl_timeline_status.setText(
            "Importa un clip FBX compatible para habilitar el reproductor."
        )


def _refresh_animation_for_model(window):
    window.kpl_skinned_meshes = []
    skin_error = ""
    if window.project.model_path and window.scene_hierarchy:
        try:
            window.kpl_skinned_meshes, _nodes = load_skinned_meshes(
                window.project.model_path
            )
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            skin_error = str(exc)

    clips = []
    scene = getattr(window, "scene", None)
    metadata = (scene.metadata or {}).get("kpl_fbx", {}) if scene is not None else {}
    for raw in metadata.get("animation_clips", []):
        clips.append(AnimationClip.from_dict(raw))

    known_paths = {clip.source_path for clip in clips}
    for path in getattr(window.project, "animation_paths", []):
        if path in known_paths:
            continue
        imported, _scene = load_animation_clips(path)
        clips.extend(imported)
        known_paths.add(path)

    rig_names = {str(node.get("name", "")) for node in window.scene_hierarchy}
    compatible = []
    for clip in clips:
        retargeted, missing = retarget_clip_to_rig(clip, rig_names)
        if not retargeted.tracks:
            raise ValueError(
                f"El clip {clip.name!r} no tiene canales compatibles: "
                + ", ".join(missing[:8])
            )
        compatible.append(retargeted)
    _set_animation_clips(window, compatible)
    if skin_error:
        window.kpl_timeline_status.setText(f"No se pudo preparar el skinning: {skin_error}")
        return
    if compatible and not window.kpl_skinned_meshes:
        window.kpl_timeline_status.setText(
            "Clip listo; el archivo no contiene pesos de skinning y solo se animará el esqueleto."
        )


def _bind_animation_to_model(window):
    if getattr(window, "_kpl_animation_bound", False):
        return
    original_show_model = window._show_model

    def show_model_and_refresh(path):
        previous_path = (
            Path(window.project.model_path).resolve()
            if window.project.model_path else None
        )
        previous_animation_paths = list(
            getattr(window.project, "animation_paths", [])
        )
        result = original_show_model(path)
        mesh_count = int(getattr(window.viewer, "mesh_count", 0))
        empty_hint = getattr(window, "kpl_viewport_empty_hint", None)
        if empty_hint is not None:
            empty_hint.setVisible(mesh_count == 0)
        if mesh_count == 0:
            window.statusBar().showMessage(
                "FBX cargado sin mallas visibles en el viewport; revisa la jerarquía y los diagnósticos de importación."
            )
        _refresh_animation_for_model(window)
        current_path = Path(window.project.model_path).resolve() if window.project.model_path else None
        if (
            previous_path is not None
            and current_path != previous_path
            and previous_animation_paths
        ):
            window.statusBar().showMessage(
                "Se limpió la lista de clips externos porque cambió el personaje."
            )
        return result

    window._show_model = show_model_and_refresh
    original_new_project = window.new_project

    def new_project_and_clear():
        window.kpl_animation_timer.stop()
        result = original_new_project()
        window.kpl_skinned_meshes = []
        _set_animation_clips(window, [])
        return result

    window.new_project = new_project_and_clear

    if hasattr(window, "_open_project_path"):
        original_open_project = window._open_project_path

        def open_project_with_layout(path):
            result = original_open_project(path)
            layout_state = dict(getattr(window.project, "layout_state", {}) or {})
            dock_hex = str(layout_state.get("docks", "") or "")
            geometry_hex = str(layout_state.get("geometry", "") or "")
            if dock_hex:
                try:
                    window.restoreState(QByteArray.fromHex(dock_hex.encode("ascii")))
                except Exception:
                    pass
            if geometry_hex:
                try:
                    window.restoreGeometry(QByteArray.fromHex(geometry_hex.encode("ascii")))
                except Exception:
                    pass
            viewport_state = dict(getattr(window.project, "viewport_state", {}) or {})
            camera_view = str(viewport_state.get("camera_view", "") or "")
            if camera_view:
                camera_selector = getattr(window, "kpl_camera_selector", None)
                if camera_selector is not None:
                    index = camera_selector.findData(camera_view)
                    if index >= 0:
                        camera_selector.setCurrentIndex(index)
                else:
                    window.viewer.set_camera_view(camera_view)
            _refresh_details_chains(window)
            _refresh_details_presets(window)
            return result

        window._open_project_path = open_project_with_layout

    if hasattr(window, "save_project"):
        original_save_project = window.save_project

        def save_project_with_layout(*args, **kwargs):
            window.project.layout_state["docks"] = window.saveState().toHex().data().decode("ascii")
            window.project.layout_state["geometry"] = window.saveGeometry().toHex().data().decode("ascii")
            viewport_view = getattr(window, "kpl_viewport", None)
            window.project.viewport_state["camera_view"] = getattr(
                viewport_view, "_kpl_camera_view", "three_quarter"
            )
            return original_save_project(*args, **kwargs)

        window.save_project = save_project_with_layout
    window._kpl_animation_bound = True
    if getattr(window, "scene", None) is not None:
        _refresh_animation_for_model(window)


def _reset_character_physics(window):
    window.kpl_physics_cache = {}
    _evaluate_animation_frame(window, window.kpl_animation_current_frame)
    window.statusBar().showMessage("Simulación física reiniciada")


def _select_animation_clip(window, index):
    if index < 0 or index >= len(window.kpl_animation_clips):
        return
    clip = window.kpl_animation_clips[index]
    window.kpl_physics_cache = {}
    source_fps = float(getattr(clip, "ticks_per_second", 30.0) or 30.0)
    if not math.isfinite(source_fps) or source_fps <= 0:
        source_fps = 30.0
    window.kpl_animation_frame_rate = source_fps
    max_frame = max(1, int(math.ceil(clip.duration_seconds * source_fps)))
    slider = window.kpl_timeline_slider
    slider.blockSignals(True)
    slider.setRange(0, max_frame)
    slider.setValue(0)
    slider.blockSignals(False)
    window.kpl_animation_current_frame = 0
    window.kpl_animation_playback_time = 0.0
    window.kpl_animation_play_button.setText("▶")
    window.kpl_animation_play_button.setEnabled(True)
    window.kpl_timeline_status.setText(
        f"{clip.name} · {len(clip.tracks)} canales · "
        f"{clip.duration_seconds:.2f} s · {source_fps:.3g} fps fuente"
    )
    _evaluate_animation_frame(window, 0)


def _evaluate_animation_frame(window, frame):
    clip = _current_clip(window)
    if clip is None:
        return
    frame = max(0, min(int(frame), window.kpl_timeline_slider.maximum()))
    seconds = frame / window.kpl_animation_frame_rate
    if not window.kpl_animation_timer.isActive():
        window.kpl_animation_playback_time = seconds
    try:
        local = sample_clip_local_transforms(clip, window.scene_hierarchy, seconds)
        reference_globals = compute_global_transforms(
            window.scene_hierarchy,
            rotation_overrides=window.project.bone_rotations,
            local_overrides=local,
        )
        globals_by_name = dict(reference_globals)
        if getattr(window, "kpl_physics_enabled", None) and window.kpl_physics_enabled.isChecked():
            rest_globals = compute_global_transforms(window.scene_hierarchy)
            physics_local_overrides = dict(local)
            for group in getattr(window.project, "groups", []) or []:
                if not group.root_bone:
                    continue
                chain = collect_chain_bones(
                    window.scene_hierarchy,
                    group.root_bone,
                    getattr(group, "exclude_bones", []) or [],
                    True,
                )
                cache_key = (
                    str(group.name),
                    tuple(str(name) for name in chain),
                )
                state = window.kpl_physics_cache.get(cache_key)
                params = _effective_chain_params(window, group)
                final_local, state = simulate_character_chain(
                    window.scene_hierarchy,
                    reference_globals,
                    rest_globals,
                    chain,
                    params=params,
                    state=state,
                    fixed_dt=window.project.simulation_config.get(
                        "fixed_timestep", 1.0 / 60.0
                    ),
                    colliders=getattr(window.project, "colliders", []) or [],
                )
                window.kpl_physics_cache[cache_key] = state
                physics_local_overrides.update(final_local)
            globals_by_name = compute_global_transforms(
                window.scene_hierarchy,
                rotation_overrides=window.project.bone_rotations,
                local_overrides=physics_local_overrides,
            )
        for mesh in window.kpl_skinned_meshes:
            if mesh.source_mesh_index is None:
                continue
            vertices = skin_vertices(mesh, globals_by_name)
            window.viewer.set_skinned_mesh_vertices(mesh.source_mesh_index, vertices)
        posed_nodes = [
            dict(node, local_transform=local.get(
                str(node.get("name", "")),
                node.get("local_transform"),
            ).tolist() if str(node.get("name", "")) in local else node.get("local_transform"))
            for node in window.scene_hierarchy
        ]
        window.viewer.set_skeleton(posed_nodes, window.project.bone_rotations)
    except (KeyError, ValueError, np.linalg.LinAlgError) as exc:
        window.kpl_animation_timer.stop()
        window.kpl_animation_play_button.setText("▶")
        window.kpl_timeline_status.setText(f"Error al evaluar la pose: {exc}")
        return
    window.kpl_animation_current_frame = frame
    window.kpl_animation_frame_label.setText(
        f"Fotograma: {frame} · {seconds:.3f} s"
    )


def _advance_animation(window):
    clip = _current_clip(window)
    if clip is None:
        window.kpl_animation_timer.stop()
        return
    elapsed = max(0.0, time.perf_counter() - window.kpl_animation_last_tick)
    window.kpl_animation_last_tick = time.perf_counter()
    duration = max(0.0, float(clip.duration_seconds))
    if duration == 0.0:
        _stop_animation_playback(window, reset=False)
        return
    current_time = (
        window.kpl_animation_playback_time
        + elapsed * window.kpl_animation_speed.value()
    )
    if current_time >= duration:
        if window.kpl_animation_loop.isChecked():
            current_time %= duration
        else:
            _stop_animation_playback(window, reset=False)
            current_time = duration
    window.kpl_animation_playback_time = current_time
    frame = min(
        window.kpl_timeline_slider.maximum(),
        int(round(current_time * window.kpl_animation_frame_rate)),
    )
    slider = window.kpl_timeline_slider
    if slider.value() == frame:
        _evaluate_animation_frame(window, frame)
    else:
        slider.setValue(frame)


def _toggle_animation_playback(window):
    if _current_clip(window) is None:
        return
    if window.kpl_animation_timer.isActive():
        window.kpl_animation_timer.stop()
        window.kpl_animation_play_button.setText("▶")
    else:
        window.kpl_animation_playback_time = (
            window.kpl_timeline_slider.value() / window.kpl_animation_frame_rate
        )
        window.kpl_animation_last_tick = time.perf_counter()
        window.kpl_animation_play_button.setText("Ⅱ")
        window.kpl_animation_timer.start()


def _stop_animation_playback(window, reset=True):
    window.kpl_animation_timer.stop()
    window.kpl_animation_play_button.setText("▶")
    if reset and window.kpl_timeline_slider.isEnabled():
        window.kpl_timeline_slider.setValue(0)


def _import_animation_clip(window):
    if not window.scene_hierarchy:
        QMessageBox.information(
            window, "Importa un personaje primero",
            "Carga el personaje cuyo esqueleto recibirá el clip.",
        )
        return
    path, _filter = QFileDialog.getOpenFileName(
        window, "Importar animación FBX", "", "Animación FBX (*.fbx)"
    )
    if not path:
        return
    try:
        clips, _scene = load_animation_clips(path)
        rig_names = {str(node.get("name", "")) for node in window.scene_hierarchy}
        compatible_clips = []
        for clip in clips:
            retargeted, missing = retarget_clip_to_rig(clip, rig_names)
            if not retargeted.tracks:
                raise ValueError(
                    f"El clip {clip.name!r} no es compatible; faltan nodos: "
                    + ", ".join(missing[:8])
                )
            compatible_clips.append(retargeted)
        stored = list(window.kpl_animation_clips)
        stored.extend(compatible_clips)
        if path not in window.project.animation_paths:
            window.project.animation_paths.append(path)
        _set_animation_clips(window, stored)
        window.kpl_animation_clip_selector.setCurrentIndex(len(stored) - len(compatible_clips))
        window.statusBar().showMessage(
            f"Animación importada: {Path(path).name} · {len(clips)} clips"
        )
    except (OSError, RuntimeError, ValueError) as exc:
        QMessageBox.warning(window, "No se pudo importar la animación", str(exc))


def install_editor_shell(window) -> None:
    """Keep the 3D viewport central while docking the existing workspaces."""
    if getattr(window, "_kpl_editor_shell_installed", False):
        return

    tabs = getattr(window, "tabs", None)
    viewer = getattr(window, "viewer", None)
    if not isinstance(tabs, QTabWidget) or viewer is None:
        raise RuntimeError(
            "No se pudo integrar el HUB: se esperaba window.tabs y window.viewer."
        )

    old_central = window.takeCentralWidget()
    if old_central is None:
        raise RuntimeError("La ventana no tenía un widget central para reorganizar.")

    if old_central is not tabs:
        old_central.setParent(None)
    tabs.setParent(None)
    viewer.setParent(None)

    window.setCentralWidget(_build_viewport_central(window, viewer))
    _install_project_toolbar(window)
    window.setDockNestingEnabled(True)

    left = _make_dock(
        window, "SCENE OUTLINER", "kplSceneOutlinerDock",
        Qt.DockWidgetArea.LeftDockWidgetArea,
    )
    _populate_outliner(window, left)

    right = _make_dock(
        window, "DETAILS", "kplDetailsDock",
        Qt.DockWidgetArea.RightDockWidgetArea,
    )
    _populate_details(window, right)

    bottom = _make_dock(
        window, "TIMELINE", "kplTimelineOnlyDock",
        Qt.DockWidgetArea.BottomDockWidgetArea,
    )
    _populate_timeline(window, bottom, tabs)
    _populate_collision_workspace(window, tabs)

    tools = _make_dock(
        window, "HERRAMIENTAS", "kplWorkspaceDock",
        Qt.DockWidgetArea.RightDockWidgetArea,
    )
    tools.setWidget(tabs)
    window.tabifyDockWidget(right, tools)
    right.raise_()

    window.resizeDocks([left], [255], Qt.Orientation.Horizontal)
    window.resizeDocks([right, tools], [340, 340], Qt.Orientation.Horizontal)
    window.resizeDocks([bottom], [175], Qt.Orientation.Vertical)
    bottom.setMinimumHeight(145)

    view_menu = window.menuBar().addMenu("Ventana")
    for dock in (left, right, tools, bottom):
        view_menu.addAction(dock.toggleViewAction())
    view_menu.addSeparator()
    reset_layout = view_menu.addAction("Restablecer diseño")
    reset_layout.triggered.connect(
        lambda _checked=False: _reset_editor_layout(window, left, right, tools, bottom)
    )
    window.kpl_view_menu = view_menu
    window.kpl_workspace_dock = tools

    workspace_menu = window.menuBar().addMenu("Herramientas")
    show_tools = workspace_menu.addAction("Mostrar herramientas")
    show_tools.triggered.connect(tools.raise_)
    for index in range(tabs.count()):
        caption = tabs.tabText(index)
        action = workspace_menu.addAction(caption)
        action.triggered.connect(
            lambda _checked=False, tab_index=index:
            (tabs.setCurrentIndex(tab_index), tools.raise_())
        )

    physics_menu = window.menuBar().addMenu("Físicas")
    open_details = physics_menu.addAction("Parámetros globales y cadena seleccionada")
    open_details.triggered.connect(right.raise_)
    global_menu = physics_menu.addMenu("Ajuste rápido de parámetros globales")
    for key, label in (
        ("damping", "Damping"),
        ("stiffness", "Stiffness"),
        ("world_damping_location", "Damping mundial · posición"),
        ("world_damping_rotation", "Damping mundial · rotación"),
        ("collision_radius", "Radio de colisión"),
        ("limit_angle", "Límite angular"),
    ):
        action = global_menu.addAction(label)
        action.triggered.connect(
            lambda _checked=False, field=key:
            _focus_global_parameter(window, right, field)
        )

    settings = QSettings("KawaiiPhysicsLab", "KawaiiPhysicsLab")
    geometry = settings.value("main_geometry")
    if isinstance(geometry, QByteArray):
        window.restoreGeometry(geometry)
    dock_layout = settings.value("dock_layout")
    if isinstance(dock_layout, QByteArray):
        window.restoreState(dock_layout)

    original_close = window.closeEvent

    def close_event(event):
        settings.setValue("main_geometry", window.saveGeometry())
        settings.setValue("dock_layout", window.saveState())
        try:
            project_layout = getattr(window.project, "layout_state", None)
            if project_layout is not None:
                project_layout["docks"] = window.saveState().toHex().data().decode("ascii")
                project_layout["geometry"] = window.saveGeometry().toHex().data().decode("ascii")
        except Exception:
            pass
        original_close(event)

    window.closeEvent = close_event
    _bind_animation_to_model(window)
    window._kpl_editor_shell_installed = True


def _reset_editor_layout(window, left, right, tools, bottom):
    left.setFloating(False)
    right.setFloating(False)
    tools.setFloating(False)
    bottom.setFloating(False)
    left.show()
    right.show()
    tools.show()
    bottom.show()
    window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, left)
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, right)
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, tools)
    window.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, bottom)
    window.tabifyDockWidget(right, tools)
    right.raise_()
    window.resizeDocks([left], [270], Qt.Orientation.Horizontal)
    window.resizeDocks([right, tools], [340, 340], Qt.Orientation.Horizontal)
    window.resizeDocks([bottom], [175], Qt.Orientation.Vertical)


def _focus_global_parameter(window, details_dock, key):
    spin = getattr(window, "kpl_details_global_spins", {}).get(key)
    if spin is None:
        return
    details_dock.raise_()
    scroll = getattr(window, "kpl_details_scroll", None)
    if scroll is not None:
        scroll.ensureWidgetVisible(spin)
    spin.setFocus()
    spin.selectAll()


def _select_details_chain(window, row):
    groups = getattr(window.project, "groups", []) or []
    if row < 0 or row >= len(groups):
        chain_name = getattr(window, "kpl_details_chain_name", None)
        if chain_name is not None:
            chain_name.clear()
        return
    group = groups[row]
    window._kpl_details_loading = True
    chain_name = getattr(window, "kpl_details_chain_name", None)
    root_bone = getattr(window, "kpl_details_root_bone", None)
    bones_edit = getattr(window, "kpl_details_bones", None)
    excludes_edit = getattr(window, "kpl_details_excludes", None)
    if chain_name is not None:
        chain_name.setText(str(group.name))
    if root_bone is not None:
        root_bone.setText(str(group.root_bone))
    if bones_edit is not None:
        bones_edit.setPlainText("\n".join(str(name) for name in group.bones))
    if excludes_edit is not None:
        excludes_edit.setPlainText("\n".join(str(name) for name in group.exclude_bones))
    effective = _effective_chain_params(window, group)
    overrides = set(getattr(group, "override_keys", []) or [])
    for key, (override, spin) in getattr(window, "kpl_details_chain_param_controls", {}).items():
        override.blockSignals(True)
        spin.blockSignals(True)
        override.setChecked(key in overrides)
        spin.setEnabled(key in overrides)
        spin.setValue(float(effective.get(key, 0.0)))
        override.blockSignals(False)
        spin.blockSignals(False)
    window._kpl_details_loading = False
    window.statusBar().showMessage(
        f"Cadena seleccionada: {group.name} · raíz {group.root_bone or 'sin definir'}"
    )


def _refresh_details_chains(window):
    selector = getattr(window, "kpl_details_chain_selector", None)
    if selector is None:
        return
    previous = selector.currentRow()
    selector.blockSignals(True)
    selector.clear()
    for group in getattr(window.project, "groups", []) or []:
        selector.addItem(f"{group.name} · {group.root_bone or 'sin root'}")
    if getattr(window.project, "groups", []):
        selector.setCurrentRow(max(0, min(previous, len(window.project.groups) - 1)))
    selector.blockSignals(False)
    _select_details_chain(window, selector.currentRow())


def _create_details_chain(window):
    name, ok = QInputDialog.getText(
        window, "Crear cadena", "Nombre de la cadena:", text="Nueva cadena"
    )
    if not ok or not name.strip():
        return
    root = str(getattr(window, "selected_scene_node", "") or "")
    group_type = getattr(window, "_kpl_physics_group_type", None)
    try:
        from kawaii_lab.project import PhysicsGroup
    except ImportError:
        return
    group = PhysicsGroup(name=name.strip(), root_bone=root)
    if hasattr(group, "override_keys"):
        group.override_keys = []
    window.project.groups.append(group)
    _refresh_details_chains(window)
    window.kpl_details_chain_selector.setCurrentRow(len(window.project.groups) - 1)
    window.statusBar().showMessage(f"Cadena creada: {name.strip()}")


def _duplicate_details_chain(window):
    selector = getattr(window, "kpl_details_chain_selector", None)
    groups = getattr(window.project, "groups", []) or []
    index = selector.currentRow() if selector is not None else -1
    if index < 0 or index >= len(groups):
        return
    import copy
    duplicate = copy.deepcopy(groups[index])
    duplicate.name = f"{duplicate.name} copia"
    groups.append(duplicate)
    _refresh_details_chains(window)
    selector.setCurrentRow(len(groups) - 1)


def _delete_details_chain(window):
    selector = getattr(window, "kpl_details_chain_selector", None)
    groups = getattr(window.project, "groups", []) or []
    index = selector.currentRow() if selector is not None else -1
    if index < 0 or index >= len(groups):
        return
    name = groups[index].name
    answer = QMessageBox.question(
        window, "Eliminar cadena",
        f"¿Eliminar la cadena '{name}'?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
    )
    if answer != QMessageBox.StandardButton.Yes:
        return
    groups.pop(index)
    _refresh_details_chains(window)


def _save_details_chain(window):
    if getattr(window, "_kpl_details_loading", False):
        return
    selector = getattr(window, "kpl_details_chain_selector", None)
    groups = getattr(window.project, "groups", []) or []
    index = selector.currentRow() if selector is not None else -1
    if index < 0 or index >= len(groups):
        return
    group = groups[index]
    group.name = window.kpl_details_chain_name.text().strip() or group.name
    group.root_bone = window.kpl_details_root_bone.text().strip()
    group.bones = [
        line.strip()
        for line in window.kpl_details_bones.toPlainText().splitlines()
        if line.strip()
    ]
    group.exclude_bones = [
        line.strip()
        for line in window.kpl_details_excludes.toPlainText().splitlines()
        if line.strip()
    ]
    overrides = set(getattr(group, "override_keys", []) or [])
    for key, (override, spin) in window.kpl_details_chain_param_controls.items():
        if override.isChecked():
            overrides.add(key)
            group.params[key] = float(spin.value())
        else:
            overrides.discard(key)
            group.params.pop(key, None)
    group.override_keys = sorted(overrides)
    _refresh_details_chains(window)


def _reset_details_overrides(window):
    selector = getattr(window, "kpl_details_chain_selector", None)
    groups = getattr(window.project, "groups", []) or []
    index = selector.currentRow() if selector is not None else -1
    if index < 0 or index >= len(groups):
        return
    group = groups[index]
    old_overrides = list(getattr(group, "override_keys", []) or [])
    for key in old_overrides:
        group.params.pop(key, None)
    group.override_keys = []
    _select_details_chain(window, index)


def _refresh_details_presets(window):
    selector = getattr(window, "kpl_details_preset_selector", None)
    if selector is None:
        return
    previous = selector.currentText()
    selector.blockSignals(True)
    selector.clear()
    for preset in getattr(window.project, "presets", []) or []:
        selector.addItem(str(preset.get("name", "Preset")))
    if previous:
        index = selector.findText(previous)
        if index >= 0:
            selector.setCurrentIndex(index)
    selector.blockSignals(False)


def _save_details_preset(window):
    name, ok = QInputDialog.getText(
        window, "Guardar preset", "Nombre:", text="Nuevo preset"
    )
    if not ok or not name.strip():
        return
    params = _global_physics_defaults(window)
    window.project.presets = list(getattr(window.project, "presets", []) or [])
    window.project.presets.append({"name": name.strip(), "params": params})
    _refresh_details_presets(window)
    window.kpl_details_preset_selector.setCurrentIndex(
        window.kpl_details_preset_selector.count() - 1
    )


def _load_details_preset(window):
    presets = getattr(window.project, "presets", []) or []
    selector = getattr(window, "kpl_details_preset_selector", None)
    index = selector.currentIndex() if selector is not None else -1
    if index < 0 or index >= len(presets):
        return
    params = dict(presets[index].get("params", {}) or {})
    selector_group = getattr(window, "kpl_details_chain_selector", None)
    chain_index = selector_group.currentRow() if selector_group is not None else -1
    if chain_index >= 0 and getattr(window.project, "groups", []):
        group = window.project.groups[chain_index]
        group.params.update(params)
        group.override_keys = sorted(set(getattr(group, "override_keys", []) or []) | set(params))
        _select_details_chain(window, chain_index)
    else:
        window.project.global_physics.update(params)
        for key, spin in getattr(window, "kpl_details_global_spins", {}).items():
            if key in params:
                spin.setValue(float(params[key]))


def _duplicate_details_preset(window):
    presets = getattr(window.project, "presets", []) or []
    selector = getattr(window, "kpl_details_preset_selector", None)
    index = selector.currentIndex() if selector is not None else -1
    if index < 0 or index >= len(presets):
        return
    import copy
    duplicate = copy.deepcopy(presets[index])
    duplicate["name"] = f"{duplicate['name']} copia"
    presets.append(duplicate)
    _refresh_details_presets(window)
    selector.setCurrentIndex(len(presets) - 1)


def _delete_details_preset(window):
    presets = getattr(window.project, "presets", []) or []
    selector = getattr(window, "kpl_details_preset_selector", None)
    index = selector.currentIndex() if selector is not None else -1
    if index < 0 or index >= len(presets):
        return
    presets.pop(index)
    _refresh_details_presets(window)


def _populate_collision_workspace(window, workspaces):
    for index in range(workspaces.count()):
        if workspaces.tabText(index) == "8 · Colisiones":
            return
    page = QWidget(workspaces)
    layout = QHBoxLayout(page)

    left = QVBoxLayout()
    list_widget = QListWidget(page)
    list_widget.setObjectName("kplColliderList")
    left.addWidget(list_widget, 1)
    add_row = QHBoxLayout()
    for kind, label in (("spherical", "Esfera"), ("capsule", "Cápsula"), ("planar", "Plano")):
        button = QPushButton(label, page)
        button.clicked.connect(
            lambda _checked=False, selected_kind=kind:
            _add_collider(window, list_widget, selected_kind)
        )
        add_row.addWidget(button)
    left.addLayout(add_row)
    remove = QPushButton("Eliminar collider", page)
    remove.clicked.connect(lambda: _remove_collider(window, list_widget))
    left.addWidget(remove)
    layout.addLayout(left, 1)

    form_host = QWidget(page)
    form = QFormLayout(form_host)
    name_edit = QLineEdit(form_host)
    bone_edit = QLineEdit(form_host)
    enabled = QCheckBox("Collider habilitado", form_host)
    radius = QDoubleSpinBox(form_host)
    radius.setRange(0.0, 100000.0)
    radius.setDecimals(3)
    length = QDoubleSpinBox(form_host)
    length.setRange(0.0, 100000.0)
    length.setDecimals(3)
    offset_xyz = []
    for axis in ("X", "Y", "Z"):
        spin = QDoubleSpinBox(form_host)
        spin.setRange(-100000.0, 100000.0)
        spin.setDecimals(3)
        offset_xyz.append(spin)
        form.addRow(f"Offset {axis}", spin)
    rotation_xyz = []
    for axis in ("Pitch", "Yaw", "Roll"):
        spin = QDoubleSpinBox(form_host)
        spin.setRange(-360.0, 360.0)
        spin.setDecimals(2)
        rotation_xyz.append(spin)
        form.addRow(axis, spin)
    form.addRow("Nombre", name_edit)
    form.addRow("Hueso conductor", bone_edit)
    form.addRow(enabled)
    form.addRow("Radio", radius)
    form.addRow("Longitud", length)
    layout.addWidget(form_host, 2)

    def refresh():
        list_widget.blockSignals(True)
        list_widget.clear()
        for collider in getattr(window.project, "colliders", []) or []:
            kind = str(collider.get("kind", "spherical")).capitalize()
            name = str(collider.get("name", "Collider"))
            list_widget.addItem(f"{kind}: {name}")
        list_widget.blockSignals(False)
        if list_widget.count():
            list_widget.setCurrentRow(0)

    def load_selected(*_args):
        index = list_widget.currentRow()
        colliders = getattr(window.project, "colliders", []) or []
        if index < 0 or index >= len(colliders):
            name_edit.clear()
            bone_edit.clear()
            enabled.setChecked(False)
            radius.setValue(0)
            length.setValue(0)
            return
        data = colliders[index]
        name_edit.setText(str(data.get("name", "")))
        bone_edit.setText(str(data.get("driving_bone", "")))
        enabled.setChecked(bool(data.get("enabled", True)))
        radius.setValue(float(data.get("radius", 5.0)))
        length.setValue(float(data.get("length", 10.0)))
        offset = list(data.get("offset_location", [0, 0, 0]))
        rotation = list(data.get("offset_rotation", [0, 0, 0]))
        for spin, value in zip(offset_xyz, offset + [0, 0, 0]):
            spin.blockSignals(True)
            spin.setValue(float(value))
            spin.blockSignals(False)
        for spin, value in zip(rotation_xyz, rotation + [0, 0, 0]):
            spin.blockSignals(True)
            spin.setValue(float(value))
            spin.blockSignals(False)
        _sync_collider_viewer(window, list_widget)

    def save_selected(*_args):
        index = list_widget.currentRow()
        colliders = getattr(window.project, "colliders", []) or []
        if index < 0 or index >= len(colliders):
            return
        data = colliders[index]
        data["name"] = name_edit.text().strip() or data.get("name", "Collider")
        data["driving_bone"] = bone_edit.text().strip()
        data["enabled"] = enabled.isChecked()
        data["radius"] = float(radius.value())
        data["length"] = float(length.value())
        data["offset_location"] = [float(spin.value()) for spin in offset_xyz]
        data["offset_rotation"] = [float(spin.value()) for spin in rotation_xyz]
        refresh()
        _sync_collider_viewer(window, list_widget)

    list_widget.currentRowChanged.connect(load_selected)
    for control in (
        name_edit, bone_edit, enabled, radius, length,
        *offset_xyz, *rotation_xyz,
    ):
        if isinstance(control, QLineEdit):
            control.textChanged.connect(save_selected)
        elif isinstance(control, QCheckBox):
            control.toggled.connect(save_selected)
        else:
            control.valueChanged.connect(save_selected)

    refresh()
    scroll = QScrollArea(workspaces)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(page)
    workspaces.addTab(scroll, "8 · Colisiones")
    window.kpl_collider_list = list_widget


def _sync_collider_viewer(window, list_widget):
    colliders = getattr(window.project, "colliders", []) or []
    index = list_widget.currentRow()
    selected = (
        str(colliders[index].get("name", ""))
        if 0 <= index < len(colliders) else None
    )
    if hasattr(window.viewer, "set_colliders"):
        window.viewer.set_colliders(colliders, selected)


def _add_collider(window, list_widget, kind):
    colliders = getattr(window.project, "colliders", None)
    if colliders is None:
        colliders = []
        window.project.colliders = colliders
    number = len(colliders) + 1
    colliders.append({
        "name": f"{kind.capitalize()}_{number}",
        "kind": kind,
        "enabled": True,
        "driving_bone": "",
        "offset_location": [0.0, 0.0, 0.0],
        "offset_rotation": [0.0, 0.0, 0.0],
        "radius": 5.0,
        "length": 10.0,
        "limit_type": "Outer",
    })
    list_widget.clear()
    for collider in colliders:
        list_widget.addItem(
            f"{str(collider.get('kind', 'spherical')).capitalize()}: "
            f"{collider.get('name', 'Collider')}"
        )
    list_widget.setCurrentRow(len(colliders) - 1)
    _sync_collider_viewer(window, list_widget)


def _remove_collider(window, list_widget):
    index = list_widget.currentRow()
    colliders = getattr(window.project, "colliders", []) or []
    if index < 0 or index >= len(colliders):
        return
    colliders.pop(index)
    list_widget.clear()
    for collider in colliders:
        list_widget.addItem(
            f"{str(collider.get('kind', 'spherical')).capitalize()}: "
            f"{collider.get('name', 'Collider')}"
        )
    _sync_collider_viewer(window, list_widget)
