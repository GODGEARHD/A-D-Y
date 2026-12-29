from configparser import ConfigParser, Error
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    language: str = "es-ES"
    notify: bool = True
    audio: bool = False

    def __post_init__(self):
        if self.language not in ("es-ES", "en-US"):
            raise ValueError("Expected es-ES or en-US")

    @classmethod
    def load(cls, root: Path):
        path = root / "settings.ini"
        if not path.exists():
            path = root / "config.ini"
        if not path.exists():
            return cls()
        data = path.read_text(encoding="utf-8-sig").strip().removesuffix("--EOF--")
        parser = ConfigParser(interpolation=None)
        try:
            parser.read_string("[ady]\n" + data)
            section = parser["ady"]
            return cls(
                section.get("language", "es-ES").strip("'\""),
                section.getboolean("mayus_notifier", True),
                section.getboolean("mayus_audio", False),
            )
        except Error as exc:
            raise ValueError(f"{path.name}: {exc}") from exc

    def save(self, root: Path):
        tmp = root / "settings.ini.tmp"
        tmp.write_text(
            f"language = '{self.language}'\nmayus_notifier = {self.notify}\nmayus_audio = {self.audio}\n",
            encoding="utf-8",
        )
        tmp.replace(root / "settings.ini")
