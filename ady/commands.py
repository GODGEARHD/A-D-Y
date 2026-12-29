import re
from dataclasses import dataclass

from .calculator import fold, number


@dataclass(frozen=True)
class Command:
    action: str
    argument: str = ""


PHRASES = {
    "hello": "hola|hola buenas|hello|hi|what's up dog",
    "about": "preséntate|quién eres|present yourself|who are you",
    "dismiss": "calla|cállate|nada|shut up|nothing|cancel|cancelar",
    "exit": "apágate|shut yourself down|salir|quit",
    "play": (
        "pon música|pon la música|dale al play|para la música|dale al pause|play|pause|play music|"
        "put the music|put music|hit play|stop the music|hit pause"
    ),
    "next": "siguiente canción|pasa otra canción|pasa a otra canción|go to the next song|next song",
    "previous": (
        "canción anterior|vuelve una canción hacia atrás|pon la última canción|previous song|"
        "go to the previous song|put the last song"
    ),
    "time": "dime la hora|qué hora es|tell me the time|what time is it",
    "date": "dime la fecha|qué día es hoy|tell me the date|what day is it today|what is the date",
    "en-US": "cambia inglés|cambia a inglés|change to english|switch to english",
    "es-ES": "cambia español|cambia a español|change to spanish|switch to spanish",
    "mute": (
        "mute|mute all sounds|quit all sounds|mutea el sonido|quita el sonido|quita el volumen|"
        "mutea el volumen|silencio"
    ),
    "unmute": (
        "unmute|unmute all sounds|resume all sounds|desmutea el sonido|desmutea el volumen|"
        "vuelve a poner el sonido|vuelve a poner el volumen"
    ),
}
ALIASES = {fold(phrase): action for action, phrases in PHRASES.items() for phrase in phrases.split("|")}
POWER = {
    "shutdown": ("apaga", "power off", "shut down"),
    "restart": ("reinicia", "restart", "reboot"),
    "sleep": ("suspende", "put"),
    "lock": ("bloquea", "lock"),
}
for action, (spanish, *english) in POWER.items():
    for target in ("el pc", "el ordenador", "el equipo", "el sistema", "la sesion"):
        ALIASES[f"{spanish} {target}"] = action
    for verb in english:
        for target in ("pc", "computer", "system", "session"):
            ALIASES[f"{verb} the {target}" + (" to sleep" if action == "sleep" else "")] = action

PREFIXES = {
    "search": ("busca en google", "search in google", "search google", "busca", "search"),
    "calculate": ("calcula esto", "calcula", "calculate", "cuanto es", "how much is"),
    "open": ("abre", "open"),
}
VOLUME = {
    "sube": "increase",
    "baja": "decrease",
    "pon": "set",
    "increase": "increase",
    "decrease": "decrease",
    "set": "set",
}


def wake(text: str) -> str | None:
    match = re.fullmatch(r"(?:(?:hey|oye) )?(?:ady|adi|háblame|hablame|speak|hey)\b[,.!? ]*(.*)", text.strip(), re.I)
    return match[1] if match else None


def parse(text: str) -> Command:
    original = " ".join(text.split()).strip("¿¡?! .")
    phrase = fold(original)
    if phrase in ALIASES:
        return Command(ALIASES[phrase])
    for action, prefixes in PREFIXES.items():
        for prefix in prefixes:
            if phrase == prefix or phrase.startswith(prefix + " "):
                return Command(action, original[len(prefix) :].strip())
    match = re.fullmatch(
        r"(sube|baja|pon|increase|decrease|set) (?:el |the )?(?:volumen?|sonido|sound)"
        r"(?: (?:a |al |at |to |by )?(.+?))?(?: ?%| por ciento| percent)?",
        phrase,
    )
    if match:
        action = VOLUME[match[1]]
        try:
            amount = number(match[2] or ("" if action == "set" else "5"))
        except ValueError:
            return Command("invalid_volume")
        if 0 <= amount <= 100:
            return Command(action, str(amount))
        return Command("invalid_volume")
    return Command("unknown")
