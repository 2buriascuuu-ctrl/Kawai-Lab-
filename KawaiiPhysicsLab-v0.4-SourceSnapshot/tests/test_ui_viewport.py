import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_character_tab_exposes_editor_viewport_controls():
    from PySide6.QtWidgets import QApplication, QMenu
    from kawaii_lab.app import MainWindow
    from kawaii_lab.editor_shell import install_editor_shell

    application = QApplication.instance() or QApplication(["KawaiiPhysicsLabTest"])
    window = MainWindow()
    try:
        install_editor_shell(window)
        assert window.viewer is not None
        assert callable(window.viewer.set_materials_visible)
        assert callable(window.viewer.set_skeleton_visible)
        assert callable(window.viewer.set_floor_grid_visible)
        assert window.materials_toggle.isChecked()
        assert not window.skeleton_toggle.isChecked()
        assert window.floor_toggle.isChecked()
        assert window.material_info is not None
        assert window.kpl_camera_selector.currentData() == "three_quarter"
        assert window.kpl_camera_selector.count() == 5
        assert "botón izquierdo" in window.viewer.toolTip()
        assert window.viewer._kpl_camera_view == "three_quarter"
        assert window.viewer.mesh_count == 0
        assert not window.kpl_viewport_empty_hint.isHidden()
        brand_pixmap = window.kpl_brand_logo.pixmap()
        assert brand_pixmap is not None and not brand_pixmap.isNull()
        assert window.kpl_workspace_dock.objectName() == "kplWorkspaceDock"
        assert (
            window.kpl_details_scroll.widget().layout().itemAt(1).widget()
            is window.kpl_details_global_editor
        )
        assert window.kpl_details_global_spins["damping"].parentWidget() is not None
        assert all(
            "personaje 3d" not in window.tabs.tabText(index).casefold()
            for index in range(window.tabs.count())
        )
        assert any(action.text() == "Acerca de Kawaii Physics Lab"
                   for menu in window.menuBar().findChildren(QMenu)
                   for action in menu.actions())
        assert any(menu.title() == "Herramientas"
                   for menu in window.menuBar().findChildren(QMenu))
        assert any(menu.title() == "Físicas"
                   for menu in window.menuBar().findChildren(QMenu))
    finally:
        window.close()


def test_camera_selector_changes_orientation_and_rejects_unknown_views():
    import pytest
    import trimesh
    from PySide6.QtWidgets import QApplication
    from kawaii_lab.app import MainWindow
    from kawaii_lab.editor_shell import install_editor_shell

    application = QApplication.instance() or QApplication(["KawaiiPhysicsLabTest"])
    window = MainWindow()
    try:
        install_editor_shell(window)
        index = window.kpl_camera_selector.findData("side")
        window.kpl_camera_selector.setCurrentIndex(index)
        assert window.viewer._kpl_camera_view == "side"
        window.viewer.add_mesh(trimesh.creation.box())
        window.kpl_focus_model_button.click()
        assert window.viewer.opts["elevation"] == 3
        assert window.viewer.opts["azimuth"] == 0
        with pytest.raises(ValueError, match="Vista de cámara desconocida"):
            window.viewer.set_camera_view("diagonal")
    finally:
        window.close()



def test_viewport_accepts_vertex_colored_mesh_and_selection():
    import numpy as np
    import trimesh
    from PySide6.QtWidgets import QApplication
    from kawaii_lab.app import MainWindow

    application = QApplication.instance() or QApplication(["KawaiiPhysicsLabTest"])
    window = MainWindow()
    try:
        mesh = trimesh.creation.box()
        mesh.metadata["kpl_material"] = {"mesh_index": 7}
        colors = np.tile(np.array([[210, 80, 40, 255]], dtype=np.uint8), (len(mesh.vertices), 1))
        mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh, vertex_colors=colors)

        item = window.viewer.add_mesh(mesh)
        assert item is not None
        assert window.viewer.mesh_count == 1
        assert item.opts["shader"] == "shaded"
        assert item.opts["drawFaces"] is True
        uploaded_colors = window.viewer._mesh_records[0]["vertex_colors"]
        assert uploaded_colors.dtype == np.float32
        assert np.allclose(uploaded_colors[0], [210 / 255, 80 / 255, 40 / 255, 1.0])

        window.viewer.set_selected_mesh_indices([7])
        assert window.viewer._mesh_records[0]["selected"] is True
        window.viewer.set_wireframe(True)
        window.viewer.set_wireframe(False)
    finally:
        window.close()


def test_viewport_updates_skinned_mesh_instances_in_world_space():
    import numpy as np
    import trimesh
    from PySide6.QtWidgets import QApplication
    from kawaii_lab.viewer import ModelViewer

    application = QApplication.instance() or QApplication(["KawaiiPhysicsLabTest"])
    viewer = ModelViewer()
    try:
        mesh = trimesh.creation.box()
        mesh.metadata["kpl_material"] = {"mesh_index": 3}
        mesh.metadata["kpl_scene_transform"] = np.eye(4).tolist()
        viewer.add_mesh(mesh)
        transform = trimesh.transformations.translation_matrix([4.0, 0.0, 0.0])
        mesh.metadata["kpl_scene_transform"] = transform.tolist()
        changed = mesh.vertices + np.array([1.0, 0.0, 0.0])

        assert viewer.set_skinned_mesh_vertices(3, changed) == 1
        assert np.allclose(
            viewer._mesh_records[0]["vertices"],
            changed + np.array([4.0, 0.0, 0.0]),
        )
    finally:
        viewer.close()


def test_unmaterialed_mesh_uses_visible_fallback_surface():
    import numpy as np
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication
    from kawaii_lab.viewer import ModelViewer

    application = QApplication.instance() or QApplication(["KawaiiPhysicsLabTest"])
    viewer = ModelViewer()
    try:
        mesh = SimpleNamespace(
            vertices=np.array([
                [-1.0, -1.0, 0.0], [1.0, -1.0, 0.0],
                [0.0, 1.0, 0.0],
            ]),
            faces=np.array([[0, 1, 2]], dtype=np.uint32),
            metadata={},
            visual=None,
        )
        item = viewer.add_mesh(mesh, color="#d8c8ed")
        viewer.set_materials_visible(False)
        assert item is not None
        assert viewer.mesh_count == 1
        assert viewer._mesh_records[0]["vertex_colors"] is None
        assert item.opts["shader"] == "shaded"
        assert item.opts["drawFaces"] is True
        assert item.opts["color"] == "#d8c8ed"
    finally:
        viewer.close()
