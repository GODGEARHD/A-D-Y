from types import SimpleNamespace

import pytest
from pycaw.pycaw import AudioUtilities

from ady import windows
from ady.commands import Command


@pytest.mark.parametrize(
    "action,value,expected",
    [("increase", "50", 1), ("decrease", "90", 0), ("set", "37", 0.37), ("mute", "", 1), ("unmute", "", 0)],
)
def test_volume(monkeypatch, action, value, expected):
    calls = []

    def record(level, context):
        calls.append((level, context))

    endpoint = SimpleNamespace(
        GetMasterVolumeLevelScalar=lambda: 0.75, SetMasterVolumeLevelScalar=record, SetMute=record
    )
    monkeypatch.setattr(AudioUtilities, "GetSpeakers", lambda: SimpleNamespace(EndpointVolume=endpoint))
    windows.volume(Command(action, value))
    assert calls == [(expected, None)]


def test_media_key_release(monkeypatch, tmp_path):
    events = []

    def record(count, inputs, size):
        assert size == (40 if windows.ctypes.sizeof(windows.ctypes.c_void_p) == 8 else 28)
        events.extend((event.kind, event.data.keyboard.key, event.data.keyboard.flags) for event in inputs)
        return count

    keyboard = SimpleNamespace(SendInput=record)
    monkeypatch.setattr(windows.ctypes, "windll", SimpleNamespace(user32=keyboard))
    windows.execute(Command("next"), tmp_path)
    assert events == [(1, 0xB0, 1), (1, 0xB0, 3)]
