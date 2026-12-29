from contextlib import nullcontext
from threading import Event
from types import SimpleNamespace

import pytest

from ady import speech


class Operation:
    def __init__(self, status, **data):
        self.status = speech.AsyncStatus.COMPLETED
        self.result = SimpleNamespace(status=status, **data)

    def get_results(self):
        return self.result

    def cancel(self):
        self.status = speech.AsyncStatus.CANCELED


def test_cancel():
    event = Event()
    event.set()
    operation = Operation(speech.Status.SUCCESS)
    operation.status = speech.AsyncStatus.STARTED
    with pytest.raises(TimeoutError):
        speech.wait_for(operation, event, 2)
    assert operation.status == speech.AsyncStatus.CANCELED


@pytest.mark.parametrize("background", [True, False])
@pytest.mark.parametrize(
    "status,expected",
    [
        (speech.Status.SUCCESS, speech.Result("Adi")),
        (speech.Status.NETWORK_FAILURE, speech.Result(error="network")),
        (speech.Status.MICROPHONE_UNAVAILABLE, speech.Result(error="microphone")),
        (speech.Status.TIMEOUT_EXCEEDED, speech.Result()),
    ],
)
def test_capture(monkeypatch, background, status, expected):
    device = SimpleNamespace(
        timeouts=SimpleNamespace(),
        constraints=[],
        compile_constraints_async=lambda: Operation(speech.Status.SUCCESS),
        recognize_async=lambda: Operation(status, text="Adi", confidence=speech.SpeechRecognitionConfidence.HIGH),
    )

    def factory(language):
        assert language.language_tag == "es-ES"
        return nullcontext(device)

    factory.supported_grammar_languages = factory.supported_topic_languages = [speech.Language("es-ES")]
    monkeypatch.setattr(speech, "SpeechRecognizer", factory)
    assert speech.capture("en-US", Event(), background) == speech.Result(error="pack")
    assert speech.capture("es-ES", Event(), background) == expected
    (constraint,) = device.constraints
    if background:
        assert list(constraint.commands) == speech.WAKE_PHRASES["es-ES"]
    else:
        assert constraint.scenario == speech.SpeechRecognitionScenario.DICTATION
