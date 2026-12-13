def test_pillow_is_available_for_textured_fbx_import():
    from PIL import Image

    image = Image.new("RGBA", (2, 2), (255, 0, 0, 255))
    assert image.size == (2, 2)
    assert image.getpixel((0, 0)) == (255, 0, 0, 255)


def test_gui_modules_import_without_legacy_vtk():
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
    from pyqtgraph.opengl import GLViewWidget
    from kawaii_lab.viewer import ModelViewer
    from kawaii_lab.app import MainWindow

    assert QOpenGLWidget is not None
    assert GLViewWidget is not None
    assert issubclass(ModelViewer, GLViewWidget)
    assert MainWindow.__name__ == "MainWindow"


def test_entrypoint_uses_packaged_runtime_png_icon(tmp_path, monkeypatch):
    import sys
    from PySide6.QtWidgets import QApplication
    from kawaii_lab.app import MainWindow
    from kawaii_lab.__main__ import apply_product_identity

    bundled_assets = tmp_path / "kawaii_lab" / "assets"
    bundled_assets.mkdir(parents=True)
    from PySide6.QtGui import QImage, QColor
    image = QImage(32, 32, QImage.Format.Format_ARGB32)
    image.fill(QColor("#c3a5ff"))
    assert image.save(str(bundled_assets / "kpl_logo_render.png"), "PNG")
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)

    application = QApplication.instance() or QApplication(["KawaiiPhysicsLabIconTest"])
    window = MainWindow()
    try:
        apply_product_identity(window)
        assert not window.windowIcon().isNull()
        assert window._kpl_icon_path == str(bundled_assets / "kpl_logo_render.png")
    finally:
        window.close()
