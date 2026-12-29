import pytest

from ady.calculator import calculate
from ady.commands import PHRASES, Command, parse, wake
from ady.settings import Settings


@pytest.mark.parametrize("action,phrases", PHRASES.items())
def test_aliases(action, phrases):
    for phrase in phrases.split("|"):
        assert parse(phrase.upper()) == Command(action)


@pytest.mark.parametrize(
    "phrase,expected",
    [
        ("¿Qué hora es?", Command("time")),
        ("apágate", Command("exit")),
        ("apaga el ordenador", Command("shutdown")),
        ("put the computer to sleep", Command("sleep")),
        ("don't restart the computer", Command("unknown")),
        ("busca en Google A&B + café", Command("search", "A&B + café")),
        ("open Music Player", Command("open", "Music Player")),
        ("sube el sonido", Command("increase", "5")),
        ("decrease volume by ten", Command("decrease", "10")),
        ("set the volume to 22%", Command("set", "22")),
        ("pon el volumen a treinta y dos", Command("set", "32")),
        ("pon el volumen a 101", Command("invalid_volume")),
        ("set volume", Command("invalid_volume")),
        ("set volume -1", Command("invalid_volume")),
        ("mute all sounds", Command("mute")),
        ("unmute all sounds", Command("unmute")),
    ],
)
def test_commands(phrase, expected):
    assert parse(phrase) == expected


@pytest.mark.parametrize(
    "phrase,answer",
    [
        ("seis por siete", "42"),
        ("forty-two plus eight", "50"),
        ("veintidós más cinco", "27"),
        ("raíz de nueve", "3"),
        ("square root of 81", "9"),
        ("1 divided by 4", "0.25"),
        ("(3+4)*5", "35"),
        ("0,25 a porcentaje", "25%"),
        ("two raised to three", "8"),
        ("negative two times three", "-6"),
        ("3x4", "12"),
        ("2**3**2", "512"),
    ],
)
def test_math(phrase, answer):
    assert calculate(phrase) == answer


@pytest.mark.parametrize("phrase", ["", "1/0", "var()", "[1]", "2**9999999", "2+" * 100, "2//3", "3;4", "raiz de -1"])
def test_invalid(phrase):
    with pytest.raises(ValueError):
        calculate(phrase)


def test_wake():
    assert wake("Hey ADY, play") == "play"
    assert wake("Oye Adi") == ""
    assert wake("ready") is None
    assert wake("Adiós") is None


def test_settings(tmp_path):
    assert Settings.load(tmp_path) == Settings()
    legacy = tmp_path / "config.ini"
    original = "mayus_audio = True\nmayus_notifier = False\nlanguage = 'en-US'\n--EOF--"
    legacy.write_text(original, encoding="utf-8")
    assert Settings.load(tmp_path) == Settings("en-US", False, True)
    Settings().save(tmp_path)
    assert Settings.load(tmp_path) == Settings()
    assert legacy.read_text(encoding="utf-8") == original


@pytest.mark.parametrize("data", ["language = xx", "mayus_audio = maybe", "missing separator"])
def test_invalid_settings(tmp_path, data):
    (tmp_path / "config.ini").write_text(data, encoding="utf-8")
    with pytest.raises(ValueError):
        Settings.load(tmp_path)
