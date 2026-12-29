import os
from threading import Event

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication, QMessageBox

from ady import desktop, windows
from ady.commands import Command
from ady.settings import Settings
from ady.speech import Result


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(tmp_path, app, monkeypatch):
    def forbidden(*args):
        pytest.fail("Unexpected external action")

    monkeypatch.setattr(windows, "execute", forbidden)
    monkeypatch.setattr(windows, "caps_enabled", lambda: False)
    monkeypatch.setattr(desktop, "recognize", forbidden)
    widget = desktop.Assistant(tmp_path, Settings())
    widget.timer.stop()
    yield widget
    widget.deleteLater()
    app.processEvents()


def test_offline(window, tmp_path):
    assert not window.wake.isChecked()
    assert window.active is None
    window.entry.setText("calcula tres por siete")
    window.send.click()
    assert window.answer.text() == "21"
    window.language.click()
    assert Settings.load(tmp_path).language == "en-US"
    window.handle("tell me the date", False)
    assert str(desktop.datetime.now().year) in window.answer.text()
    window.handle("switch to Spanish", False)
    assert window.settings.language == "es-ES"


def test_followup(window, monkeypatch):
    commands = []
    monkeypatch.setattr(windows, "execute", lambda command, root: commands.append(command))
    window.handle("busca en Google", False)
    window.handle("restart the computer", False)
    assert commands == [Command("search", "restart the computer")]
    window.handle("calcula", False)
    window.handle("nada", False)
    assert not window.pending


@pytest.mark.parametrize("phrase", ["restart the computer", "apaga el equipo", "suspende el pc", "lock the system"])
def test_confirmation(window, monkeypatch, phrase):
    seen = []

    def decline(*args):
        seen.append(args[-1])
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", decline)
    window.handle(phrase, False)
    assert seen == [QMessageBox.StandardButton.No]
    assert window.answer.text() == window.msg("cancelled")


def test_cancel_discards_stale_result(window):
    window.active = Event()
    window.cancel()
    window.results.put(Result("play"))
    window.tick()
    assert window.active is None


def test_error_stops_background(window):
    window.wake.setChecked(True)
    window.background = True
    window.received(Result(error="network"))
    assert not window.wake.isChecked()
    assert window.answer.text() == window.msg("network")


def test_shortcuts(tmp_path):
    folder = tmp_path / "programs"
    folder.mkdir()
    link = folder / "Player.lnk"
    link.touch()
    assert windows.shortcut(tmp_path, "player") == link
    for name in ("../Player", "*", "Player.lnk", "C:/Player"):
        with pytest.raises(FileNotFoundError):
            windows.shortcut(tmp_path, name)


def test_url(monkeypatch, tmp_path):
    urls = []
    monkeypatch.setattr(windows.webbrowser, "open", lambda url: urls.append(url) or True)
    windows.execute(Command("search", "A&B + café"), tmp_path)
    assert urls == ["https://www.google.com/search?q=A%26B+%2B+caf%C3%A9"]


def test_disabling_wake_stops_command_capture(window):
    window.wake.setChecked(True)
    window.background = False
    token = Event()
    window.active = token
    window.wake.setChecked(False)
    assert token.is_set()


def test_wake_waits_for_typed_followup(window, monkeypatch):
    window.wake.setChecked(True)
    window.handle("calcula", False)
    started = []
    monkeypatch.setattr(window, "start_capture", started.append)
    window.tick()
    assert not started


def test_tray_preferences(window, tmp_path):
    notify, audio = window.menu.actions()[2:4]
    notify.trigger()
    audio.trigger()
    assert Settings.load(tmp_path) == Settings("es-ES", False, True)
