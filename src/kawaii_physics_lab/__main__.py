import sys
from PySide6.QtWidgets import QApplication
from kawaii_physics_lab.main_window import MainWindow

def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Kawaii Physics Lab")
    app.setOrganizationName("Kawaii Physics Lab")
    window = MainWindow()
    window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
