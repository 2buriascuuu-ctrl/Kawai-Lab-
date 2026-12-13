import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_main_window_exposes_unreal_export_button():
    from PySide6.QtWidgets import QApplication, QPushButton
    from kawaii_lab.app import MainWindow

    app = QApplication.instance() or QApplication(["KawaiiPhysicsLabTest"])
    window = MainWindow()
    try:
        labels = [button.text() for button in window.findChildren(QPushButton)]
        assert "Exportar a Unreal" in labels
        assert callable(window.export_unreal)
    finally:
        window.close()
