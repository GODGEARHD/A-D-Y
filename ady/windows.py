"""Windows actions. Only fixed verbs and validated arguments cross this boundary."""

import ctypes
import os
import subprocess
import webbrowser
from pathlib import Path
from urllib.parse import urlencode

from .commands import Command

MEDIA = {"play": 0xB3, "next": 0xB0, "previous": 0xB1}


class KeyboardInput(ctypes.Structure):
    _fields_ = [
        ("key", ctypes.c_ushort),
        ("scan", ctypes.c_ushort),
        ("flags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("extra", ctypes.c_size_t),
    ]


class InputData(ctypes.Union):
    # Win32 INPUT reserves enough space for MOUSEINPUT, even for keyboard events.
    _fields_ = [
        ("keyboard", KeyboardInput),
        ("mouse", ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p) == 8 else 24)),
    ]


class Input(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_uint32), ("data", InputData)]


def send_media(key: int):
    extended, key_up = 1, 2
    events = (Input * 2)(
        *(Input(1, InputData(keyboard=KeyboardInput(key, 0, flags))) for flags in (extended, extended | key_up))
    )
    if ctypes.windll.user32.SendInput(2, events, ctypes.sizeof(Input)) != 2:
        raise OSError("Media input unavailable")


def shortcut(root: Path, name: str) -> Path:
    folder = (root / "programs").resolve()
    for path in folder.glob("*.lnk"):
        if path.stem.casefold() == name.casefold() and path.is_file() and path.resolve().parent == folder:
            return path
    raise FileNotFoundError(name)


def caps_enabled() -> bool:
    return bool(ctypes.windll.user32.GetKeyState(0x14) & 1)


def volume(command: Command):
    from pycaw.pycaw import AudioUtilities

    device = AudioUtilities.GetSpeakers()
    if device is None:
        raise OSError("No audio endpoint")
    endpoint = device.EndpointVolume
    if command.action in ("mute", "unmute"):
        endpoint.SetMute(int(command.action == "mute"), None)
        return
    value = int(command.argument) / 100
    if command.action != "set":
        sign = 1 if command.action == "increase" else -1
        value = endpoint.GetMasterVolumeLevelScalar() + sign * value
    endpoint.SetMasterVolumeLevelScalar(min(1, max(0, value)), None)


def execute(command: Command, root: Path):
    action = command.action
    if action == "search":
        if not webbrowser.open("https://www.google.com/search?" + urlencode({"q": command.argument})):
            raise OSError("Browser unavailable")
    elif action == "open":
        os.startfile(shortcut(root, command.argument))
    elif action in MEDIA:
        send_media(MEDIA[action])
    elif action in ("mute", "unmute", "set", "increase", "decrease"):
        volume(command)
    elif action in ("shutdown", "restart"):
        exe = Path(os.environ["SystemRoot"]) / "System32" / "shutdown.exe"
        subprocess.run(
            [str(exe), "/s" if action == "shutdown" else "/r", "/t", "0"],
            check=True,
            timeout=5,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    elif action == "lock":
        if not ctypes.windll.user32.LockWorkStation():
            raise ctypes.WinError()
    elif action == "sleep":
        if not ctypes.windll.powrprof.SetSuspendState(False, False, False):
            raise ctypes.WinError()
    else:
        raise ValueError(action)
