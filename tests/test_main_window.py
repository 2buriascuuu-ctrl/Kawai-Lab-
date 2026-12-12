from PySide6.QtWidgets import QDockWidget
from kawaii_physics_lab.main_window import MainWindow

def test_main_window_has_editor_panels(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    assert window.objectName() == "KawaiiPhysicsLabMainWindow"
    assert window.centralWidget() is not None
    assert window.findChild(QDockWidget, "OutlinerDock") is not None
    assert window.findChild(QDockWidget, "DetailsDock") is not None
    assert window.findChild(QDockWidget, "TimelineDock") is not None
