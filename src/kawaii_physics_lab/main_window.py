from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDockWidget, QFrame, QHBoxLayout, QLabel, QListWidget, QMainWindow,
    QPlainTextEdit, QStatusBar, QToolBar, QVBoxLayout, QWidget
)
from kawaii_physics_lab.theme import APP_QSS

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setObjectName("KawaiiPhysicsLabMainWindow")
        self.setWindowTitle("Kawaii Physics Lab")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)
        self.setStyleSheet(APP_QSS)
        self._build_menu()
        self._build_toolbar()
        self._build_viewport()
        self._build_docks()
        self.setStatusBar(QStatusBar(self))
        self.statusBar().showMessage("READY  |  UE 4.27  |  Kawaii Physics 1.11.1 target")

    def _build_menu(self):
        file_menu = self.menuBar().addMenu("&File")
        for label in ("New Project", "Open Project", "Import FBX", "Save Project"):
            action = QAction(label, self)
            action.setEnabled(label in ("New Project", "Open Project"))
            file_menu.addAction(action)
        file_menu.addSeparator()
        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        for label in ("&Edit", "&View", "&Physics", "&Help"):
            self.menuBar().addMenu(label)

    def _build_toolbar(self):
        toolbar = QToolBar("Main Toolbar", self)
        toolbar.setObjectName("MainToolbar")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        for label in ("IMPORT FBX", "PLAY", "SIMULATE", "EXPORT TO UE"):
            action = QAction(label, self)
            action.setEnabled(False)
            toolbar.addAction(action)

    def _build_viewport(self):
        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(18, 16, 18, 16)
        header = QHBoxLayout()
        eyebrow = QLabel("SCENE VIEWPORT")
        eyebrow.setObjectName("SectionEyebrow")
        header.addWidget(eyebrow)
        header.addStretch(1)
        header.addWidget(QLabel("PERSPECTIVE  |  GRID  |  LOCAL"))
        layout.addLayout(header)
        stage = QFrame()
        stage.setObjectName("ViewportStage")
        stage_layout = QVBoxLayout(stage)
        stage_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark = QLabel("KPL")
        mark.setObjectName("ViewportMark")
        headline = QLabel("Your character will appear here")
        headline.setObjectName("ViewportHeadline")
        note = QLabel("3D renderer not connected yet. FBX pipeline is the next development gate.")
        note.setObjectName("MutedText")
        for widget in (mark, headline, note):
            stage_layout.addWidget(widget, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(stage, 1)
        self.setCentralWidget(central)

    def _add_dock(self, title, name, widget, area):
        dock = QDockWidget(title, self)
        dock.setObjectName(name)
        dock.setWidget(widget)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable |
                         QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        self.addDockWidget(area, dock)
        return dock

    def _build_docks(self):
        outliner = QListWidget()
        outliner.addItems(["No project loaded", "Import a rigged FBX to populate the hierarchy"])
        self._add_dock("OUTLINER", "OutlinerDock", outliner, Qt.DockWidgetArea.LeftDockWidgetArea)
        details = QPlainTextEdit()
        details.setReadOnly(True)
        details.setPlainText("SELECT AN OBJECT\n\nObject properties and physics settings will appear here once implemented.")
        self._add_dock("DETAILS", "DetailsDock", details, Qt.DockWidgetArea.RightDockWidgetArea)
        timeline = QWidget()
        layout = QVBoxLayout(timeline)
        layout.addWidget(QLabel("ANIMATION TIMELINE"))
        layout.addWidget(QLabel("No animation loaded"))
        self._add_dock("TIMELINE", "TimelineDock", timeline, Qt.DockWidgetArea.BottomDockWidgetArea)
