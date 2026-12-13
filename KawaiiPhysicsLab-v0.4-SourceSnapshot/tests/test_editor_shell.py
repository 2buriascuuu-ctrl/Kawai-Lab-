import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_editor_shell_keeps_viewport_central_and_workspaces_docked():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDockWidget, QMenu, QScrollArea, QTabWidget
    from kawaii_lab.app import MainWindow
    from kawaii_lab.editor_shell import install_editor_shell

    app = QApplication.instance() or QApplication(["KawaiiPhysicsLabEditorShellTest"])
    window = MainWindow()
    try:
        install_editor_shell(window)
        install_editor_shell(window)  # Installation must be idempotent.

        assert window.centralWidget() is not window.tabs
        assert window.kpl_viewport is window.viewer
        assert window.viewer.parent() is window.centralWidget()
        assert isinstance(window.tabs, QTabWidget)
        assert window.tabs.count() >= 2
        assert all(
            isinstance(window.tabs.widget(index), QScrollArea)
            for index in range(window.tabs.count())
        )
        assert window.viewer.minimumHeight() <= 140
        assert window.findChild(QDockWidget, "kplSceneOutlinerDock") is not None
        assert window.findChild(QDockWidget, "kplDetailsDock") is not None
        assert window.findChild(QDockWidget, "kplTimelineOnlyDock") is not None
        assert window.kpl_timeline_slider.isEnabled() is False
        assert "Importa un clip" in window.kpl_timeline_status.text()
        assert window.kpl_animation_clip_selector.isEnabled() is False
        assert window.kpl_animation_import_button.isEnabled()
        assert window._kpl_editor_shell_installed is True
        assert window.kpl_project_toolbar.objectName() == "kplProjectToolbar"
        toolbar_actions = [action.text() for action in window.kpl_project_toolbar.actions()]
        assert "Importar FBX" in toolbar_actions
        assert "Exportar a Unreal…" not in toolbar_actions
        assert any(
            action.text() == "Exportar a Unreal…"
            for menu in window.menuBar().findChildren(QMenu)
            for action in menu.actions()
        )
        assert window.dockWidgetArea(
            window.findChild(QDockWidget, "kplSceneOutlinerDock")
        ) == Qt.DockWidgetArea.LeftDockWidgetArea
    finally:
        window.close()


def test_original_brand_assets_are_present_and_local():
    from pathlib import Path

    assets = Path(__file__).resolve().parents[1] / "kawaii_lab" / "assets"
    names = (
        "kpl_logo.svg",
        "kpl_app_icon.svg",
        "kpl_logo_monochrome.svg",
        "kpl_logo_light.svg",
        "kpl_splash.svg",
    )
    for name in names:
        content = (assets / name).read_text(encoding="utf-8")
        assert "<svg" in content
        assert 'href="http://' not in content
        assert 'href="https://' not in content


def test_details_chain_editor_can_create_duplicate_and_reset_overrides(monkeypatch):
    from PySide6.QtWidgets import QApplication
    from kawaii_lab.app import MainWindow
    from kawaii_lab.editor_shell import (
        install_editor_shell,
        _create_details_chain,
        _duplicate_details_chain,
        _reset_details_overrides,
    )

    app = QApplication.instance() or QApplication(["KawaiiPhysicsLabDetailsTest"])
    window = MainWindow()
    try:
        install_editor_shell(window)
        window.project.groups = []
        monkeypatch.setattr(
            "PySide6.QtWidgets.QInputDialog.getText",
            lambda *args, **kwargs: ("Hair", True),
        )
        _create_details_chain(window)
        assert len(window.project.groups) == 1
        window.kpl_details_chain_param_controls["damping"][0].setChecked(True)
        window.kpl_details_chain_param_controls["damping"][1].setValue(0.25)
        assert window.project.groups[0].override_keys == ["damping"]
        assert window.project.groups[0].params["damping"] == 0.25
        _duplicate_details_chain(window)
        assert len(window.project.groups) == 2
        _reset_details_overrides(window)
        assert window.project.groups[1].override_keys == []
    finally:
        window.close()


def test_timeline_transport_scrubs_steps_and_plays_a_loaded_clip():
    import numpy as np
    from PySide6.QtWidgets import QApplication
    from kawaii_lab.animation import AnimationClip, AnimationTrack, KeySeries
    from kawaii_lab.app import MainWindow
    from kawaii_lab.editor_shell import install_editor_shell, _set_animation_clips

    app = QApplication.instance() or QApplication(["KawaiiPhysicsLabTimelineTest"])
    window = MainWindow()
    try:
        install_editor_shell(window)
        window.scene_hierarchy = [
            {"name": "Root", "parent": "", "local_transform": np.eye(4).tolist()}
        ]
        clip = AnimationClip(
            name="test",
            duration=1.0,
            ticks_per_second=30.0,
            tracks=(
                AnimationTrack(
                    "Root",
                    KeySeries((0.0, 1.0), ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))),
                    None,
                    None,
                ),
            ),
        )
        _set_animation_clips(window, [clip])

        assert window.kpl_timeline_slider.isEnabled()
        assert window.kpl_timeline_slider.maximum() == 30
        window.kpl_animation_next_button.click()
        assert window.kpl_timeline_slider.value() == 1
        window.kpl_animation_play_button.click()
        assert window.kpl_animation_timer.isActive()
        window.kpl_animation_stop_button.click()
        assert not window.kpl_animation_timer.isActive()
        assert window.kpl_timeline_slider.value() == 0
    finally:
        window.close()


def test_timeline_accumulates_subframe_playback_time(monkeypatch):
    import numpy as np
    from PySide6.QtWidgets import QApplication
    from kawaii_lab.animation import AnimationClip, AnimationTrack, KeySeries
    from kawaii_lab.app import MainWindow
    from kawaii_lab.editor_shell import (
        _advance_animation,
        _set_animation_clips,
        install_editor_shell,
    )
    import kawaii_lab.editor_shell as editor_shell

    app = QApplication.instance() or QApplication(["KawaiiPhysicsLabTimelineAccumulationTest"])
    window = MainWindow()
    try:
        install_editor_shell(window)
        window.scene_hierarchy = [
            {"name": "Root", "parent": "", "local_transform": np.eye(4).tolist()}
        ]
        clip = AnimationClip(
            name="test",
            duration=1.0,
            ticks_per_second=30.0,
            tracks=(
                AnimationTrack(
                    "Root",
                    KeySeries((0.0, 1.0), ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))),
                    None,
                    None,
                ),
            ),
        )
        _set_animation_clips(window, [clip])
        window.kpl_animation_last_tick = 0.0
        window.kpl_animation_timer.start()
        ticks = iter((0.01, 0.01, 0.02, 0.02))
        monkeypatch.setattr(editor_shell.time, "perf_counter", lambda: next(ticks))

        _advance_animation(window)
        assert window.kpl_timeline_slider.value() == 0
        _advance_animation(window)

        assert window.kpl_timeline_slider.value() == 1
        assert window.kpl_animation_current_frame == 1
    finally:
        window.close()
