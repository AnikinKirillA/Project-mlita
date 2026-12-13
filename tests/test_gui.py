import pytest


widgets = pytest.importorskip("PySide6.QtWidgets", reason="Для запуска окна нужен PySide6")


def test_gui_option_dispatches_to_renderer(monkeypatch):
    import sys
    from unittest.mock import Mock

    import main

    launch = Mock()
    monkeypatch.setattr(sys, "argv", ["app", "--gui"])
    monkeypatch.setattr(main, "run_gui", launch)
    assert main.main() in (None, 0)
    launch.assert_called_once_with()


def test_main_window_can_be_created_headlessly(monkeypatch):
    from gui.renderer import MainWindow

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = widgets.QApplication.instance() or widgets.QApplication([])
    window = MainWindow()
    try:
        assert window.windowTitle() == "Верификатор программ"
        assert window.size().width() > 0
        assert window.size().height() > 0
    finally:
        window.close()
        app.processEvents()
