"""Windows recognition. Each worker owns its COM apartment and recognizer."""

from dataclasses import dataclass
from datetime import timedelta
from threading import Event
from time import monotonic

from winrt.runtime import ApartmentType, init_apartment, uninit_apartment
from winrt.windows.foundation import AsyncStatus
from winrt.windows.globalization import Language
from winrt.windows.media.speechrecognition import (
    SpeechRecognitionConfidence,
    SpeechRecognitionListConstraint,
    SpeechRecognitionScenario,
    SpeechRecognitionTopicConstraint,
    SpeechRecognizer,
)
from winrt.windows.media.speechrecognition import SpeechRecognitionResultStatus as Status

WAKE_PHRASES = {"es-ES": ["ADY", "Adi", "Oye Adi", "Háblame"], "en-US": ["ADY", "Adi", "Hey Ady", "Speak"]}


@dataclass(frozen=True)
class Result:
    text: str = ""
    error: str = ""


def wait_for(operation, cancel: Event, seconds: int):
    deadline = monotonic() + seconds
    while operation.status == AsyncStatus.STARTED:
        if cancel.wait(0.1) or monotonic() >= deadline:
            operation.cancel()
            raise TimeoutError
    return operation.get_results()


def configure(recognizer, language: str, background: bool, cancel: Event) -> bool:
    constraint = (
        SpeechRecognitionListConstraint(WAKE_PHRASES[language])
        if background
        else SpeechRecognitionTopicConstraint(SpeechRecognitionScenario.DICTATION, "dictation")
    )
    recognizer.constraints.append(constraint)
    recognizer.timeouts.initial_silence_timeout = timedelta(seconds=6)
    return wait_for(recognizer.compile_constraints_async(), cancel, 8).status == Status.SUCCESS


def capture(language: str, cancel: Event, background: bool) -> Result:
    supported = (
        SpeechRecognizer.supported_grammar_languages if background else SpeechRecognizer.supported_topic_languages
    )
    if language not in {item.language_tag for item in supported}:
        return Result(error="pack")
    with SpeechRecognizer(Language(language)) as recognizer:
        if not configure(recognizer, language, background, cancel):
            return Result(error="pack")
        if cancel.is_set():
            return Result()
        response = wait_for(recognizer.recognize_async(), cancel, 20)
        if response.status == Status.MICROPHONE_UNAVAILABLE:
            return Result(error="microphone")
        if response.status in (Status.TIMEOUT_EXCEEDED, Status.USER_CANCELED, Status.AUDIO_QUALITY_FAILURE):
            return Result()
        if response.status != Status.SUCCESS:
            return Result(error="network")
        if response.confidence in (SpeechRecognitionConfidence.REJECTED, SpeechRecognitionConfidence.LOW):
            return Result()
        return Result(response.text)


def recognize(language: str, cancel: Event, background: bool) -> Result:
    try:
        init_apartment(ApartmentType.MULTI_THREADED)
        try:
            return capture(language, cancel, background)
        finally:
            uninit_apartment()
    except PermissionError:
        return Result(error="microphone")
    except (OSError, ValueError, RuntimeError):
        return Result(error="network")
