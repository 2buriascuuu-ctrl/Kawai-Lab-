from pathlib import Path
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
        from kawaii_lab.unreal_export import PROFILES
        check("unreal-export-action", callable(window.export_unreal))
        check("unreal-profile-1-11", "kawaii_1_11" in PROFILES)
        check("material-inspector", window.material_info is not None)
        check("materials-toggle-default", window.materials_toggle.isChecked())
        check("skeleton-toggle-default", not window.skeleton_toggle.isChecked())
        check("floor-toggle-default", window.floor_toggle.isChecked())
        check("viewer-material-api", callable(window.viewer.set_materials_visible))
        check("viewer-skeleton-api", callable(window.viewer.set_skeleton_visible))
        check("window-title", window.windowTitle() == "Kawaii Physics Lab")
        check("window-logo", not window.windowIcon().isNull())
        mark("assertions-passed")
        __import__("ctypes").windll.kernel32.TerminateProcess(__import__("ctypes").c_void_p(-1), 0) if sys.platform == "win32" else os._exit(0)
    except BaseException as exc:
        mark("exception:" + type(exc).__name__ + ":" + str(exc))
        os._exit(3)

from kawaii_lab.app import main

if __name__ == "__main__":
    _install_product_identity()
    main()
