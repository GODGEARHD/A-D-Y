import subprocess
import sys
import winsound
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Thread

from comtypes import COMError
from PySide6.QtCore import QLocale, QLockFile, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtTextToSpeech import QTextToSpeech
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import windows
from .calculator import calculate
from .commands import POWER, Command, parse, wake
from .messages import MESSAGES
from .settings import ROOT, Settings
from .speech import Result, recognize


class Assistant(QWidget):
    def __init__(self, root: Path, settings: Settings):
        super().__init__()
        self.root = root
        self.settings = settings
        self.pending = None
        self.active: Event | None = None
        self.background = False
        self.results: SimpleQueue[Result] = SimpleQueue()
        self.followup = False
        self.busy = False
        self.caps = windows.caps_enabled()
        self.voice = QTextToSpeech("sapi", self)
        self.setWindowTitle("A-D-Y")
        self.setWindowIcon(QIcon(str(root / "image/LOGO-ADY.png")))
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedWidth(470)
        self.setStyleSheet("""
            QWidget { background: #151927; color: #eef2ff; font: 10pt 'Segoe UI'; }
            QLabel#answer { font: 15pt 'Segoe UI'; }
            QPushButton, QLineEdit { background: #283149; border-radius: 7px; padding: 9px; }
            QPushButton:hover, QMenu::item:selected { background: #394463; }
            QPushButton#submit { background: #95e9dd; color: #102023; font-weight: bold; }
            QMenu::item { padding: 7px 25px; }
            QLabel#note { color: #b4bfd9; font-size: 9pt; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 22)
        layout.setSpacing(14)
        top = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(self.windowIcon().pixmap(46, 46))
        top.addWidget(logo)
        top.addWidget(QLabel("A-D-Y"), 1)
        self.language = QPushButton()
        self.language.clicked.connect(self.switch)
        top.addWidget(self.language)
        layout.addLayout(top)
        self.answer = QLabel()
        self.answer.setObjectName("answer")
        self.answer.setTextFormat(Qt.TextFormat.PlainText)
        self.answer.setWordWrap(True)
        self.answer.setMinimumHeight(72)
        layout.addWidget(self.answer)
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.returnPressed.connect(self.submit)
        row.addWidget(self.entry, 1)
        self.send = QPushButton()
        self.send.setObjectName("submit")
        self.send.clicked.connect(self.submit)
        row.addWidget(self.send)
        layout.addLayout(row)
        self.listen = QPushButton()
        self.listen.clicked.connect(self.toggle)
        layout.addWidget(self.listen)
        self.wake = QCheckBox()
        self.wake.toggled.connect(self.toggle_wake)
        layout.addWidget(self.wake)
        self.note = QLabel()
        self.note.setObjectName("note")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.menu = QMenu(self)
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip("A-D-Y")
        self.tray.activated.connect(self.activate)
        self.translate()
        self.answer.setText(self.msg("hello"))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(150)

    def msg(self, key: str) -> str:
        return MESSAGES[key][int(self.settings.language == "en-US")]

    def translate(self):
        self.locale_id = QLocale(self.settings.language)
        self.voice.setLocale(self.locale_id)
        self.language.setText("English" if self.settings.language == "es-ES" else "Español")
        self.send.setText(self.msg("send"))
        self.entry.setPlaceholderText(self.msg("placeholder"))
        self.listen.setText(self.msg("listen"))
        self.wake.setText(self.msg("wake"))
        self.note.setText(self.msg("privacy"))
        self.menu.clear()
        self.menu.addAction(self.msg("show"), self.reveal)
        self.menu.addAction(self.language.text(), self.switch)
        for key in ("notify", "audio"):
            item = self.menu.addAction(self.msg(key))
            item.setCheckable(True)
            item.setChecked(getattr(self.settings, key))
            item.triggered.connect(lambda enabled, k=key: self.update_settings(**{k: enabled}))
        self.menu.addAction(self.msg("quit"), QApplication.quit)
        self.adjustSize()

    def update_settings(self, **changes):
        settings = replace(self.settings, **changes)
        try:
            settings.save(self.root)
        except OSError:
            self.answer.setText(self.msg("save"))
            self.reveal()
            self.translate()
            return False
        self.settings = settings
        return True

    def switch(self):
        self.change_language("en-US" if self.settings.language == "es-ES" else "es-ES")

    def change_language(self, language):
        self.cancel()
        self.voice.stop()
        if self.update_settings(language=language):
            self.translate()
            self.answer.setText(self.msg("language"))

    def activate(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.reveal()

    def reveal(self):
        self.show()
        self.raise_()
        self.activateWindow()
        self.entry.setFocus()

    def cue(self, name):
        path = self.root / "audio" / f"{name}.wav"
        if path.is_file():
            try:
                winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            except RuntimeError:
                pass  # Text feedback remains available without a playback device.

    def closeEvent(self, event):
        self.cancel()
        if self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
            self.cue("windowHide")
            event.ignore()
        else:
            QApplication.quit()

    def cancel(self):
        if self.active:
            self.active.set()
        self.pending = None
        self.followup = False
        self.listen.setText(self.msg("listen"))

    def toggle_wake(self, checked):
        if not checked and (self.active or self.followup):
            self.cancel()
            self.answer.setText(self.msg("cancelled"))

    def toggle(self):
        if self.active or self.followup:
            self.cancel()
            self.answer.setText(self.msg("cancelled"))
            self.wake.setChecked(False)
            return
        self.voice.stop()
        self.start_capture(False)

    def start_capture(self, background: bool):
        token = Event()
        self.active = token
        self.background = background
        self.followup = False
        self.listen.setText(self.msg("cancel"))
        if not background:
            self.cue("startListen")
        if background:
            self.listen.setText(self.msg("waiting") + " · " + self.msg("cancel"))
        elif not self.pending:
            self.answer.setText(self.msg("listening"))
        language = self.settings.language
        results = self.results

        def worker():
            result = Result(error="network")
            try:
                result = recognize(language, token, background)
            finally:
                results.put(result)

        Thread(target=worker, daemon=True).start()

    def tick(self):
        if self.busy:
            return
        caps = windows.caps_enabled()
        if caps != self.caps:
            self.caps = caps
            message = self.msg("on" if caps else "off")
            if self.settings.notify:
                self.tray.showMessage("A-D-Y", message)
            if self.settings.audio and not self.active:
                self.voice.say(message)
        if self.active:
            try:
                result = self.results.get_nowait()
            except Empty:
                return
            cancelled = self.active.is_set()
            self.active = None
            self.listen.setText(self.msg("listen"))
            if not cancelled:
                self.received(result)
        elif (self.followup or (self.wake.isChecked() and not self.pending)) and self.voice.state() in (
            QTextToSpeech.State.Ready,
            QTextToSpeech.State.Error,
        ):
            self.start_capture(not self.followup)

    def received(self, result: Result):
        if result.error:
            self.wake.setChecked(False)
            self.cancel()
            self.reveal()
            self.answer.setText(self.msg(result.error))
            return
        text = result.text
        if self.background:
            text = wake(text)
            if text is None:
                return
            self.reveal()
            if not text:
                self.followup = True
                self.answer.setText(self.msg("listening"))
                return
        else:
            self.cue("stopListen")
        if not text:
            self.cancel()
            self.answer.setText(self.msg("silent"))
            return
        self.handle(text, True)

    def submit(self):
        text = self.entry.text().strip()
        if text:
            self.entry.clear()
            if self.active:
                self.active.set()
            self.followup = False
            self.handle(text, False)

    def handle(self, text: str, spoken: bool):
        command = parse(text)
        if self.pending and command.action != "dismiss":
            command = Command(self.pending, text)
        self.pending = None
        self.busy = True
        try:
            reply = self.dispatch(command)
        except FileNotFoundError:
            reply = self.msg("missing")
        except (OSError, subprocess.SubprocessError, COMError):
            reply = self.msg("failed")
        finally:
            self.busy = False
        self.answer.setText(reply)
        self.adjustSize()
        if spoken and reply:
            self.voice.say(reply)
            self.followup = bool(self.pending)

    def dispatch(self, command: Command) -> str:
        action = command.action
        if action in ("hello", "about", "unknown", "invalid_volume"):
            return self.msg(action)
        if action == "dismiss":
            self.voice.stop()
            if self.tray.isVisible():
                self.hide()
            return self.msg("cancelled")
        if action == "exit":
            QApplication.quit()
            return ""
        if action in ("en-US", "es-ES"):
            self.change_language(action)
            return self.answer.text()
        if action == "time":
            return datetime.now().strftime("%H:%M")
        if action == "date":
            return self.locale_id.toString(datetime.now().date(), QLocale.FormatType.LongFormat)
        if action in ("search", "open", "calculate") and not command.argument:
            self.pending = action
            return self.msg(action)
        if action == "calculate":
            try:
                return calculate(command.argument)
            except ValueError:
                return self.msg("invalid_math")
        if action in POWER:
            buttons = QMessageBox.StandardButton
            if (
                QMessageBox.question(self, "A-D-Y", self.msg(action), buttons.Yes | buttons.No, buttons.No)
                != buttons.Yes
            ):
                return self.msg("cancelled")
        windows.execute(command, self.root)
        return self.msg("done")


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    lock = QLockFile(str(ROOT / ".ady.lock"))
    if not lock.tryLock(0):
        QMessageBox.warning(
            None, "A-D-Y", "Already running or folder unavailable. / Aplicación abierta o carpeta no disponible."
        )
        return 1
    try:
        settings = Settings.load(ROOT)
    except (ValueError, OSError) as exc:
        QMessageBox.critical(None, "A-D-Y", str(exc))
        return 1
    window = Assistant(ROOT, settings)
    app.aboutToQuit.connect(window.cancel)
    if QSystemTrayIcon.isSystemTrayAvailable():
        window.tray.show()
    window.reveal()
    window.cue("windowShow")
    return app.exec()
