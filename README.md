# A-D-Y

Advanced Development auxiliarY is a Windows desktop assistant for Spanish (Spain)
and English (US). Type commands or use Windows speech input. A-D-Y starts with
the microphone off. No SAO Utils or global keyboard hook is required.

## Run on Windows

Use a writable checkout on 64-bit Windows with [uv](https://docs.astral.sh/uv/).
In PowerShell at the repository root, run

```powershell
uv sync --locked --no-build
uv run --locked python -m ady
```

The project pins Python 3.13. After setup, you can also run
`.\.venv\Scripts\pythonw.exe launch.pyw` without a console. Closing the
window keeps the assistant in the system tray when available. Choose **Quit**
from the tray to stop it. A second launch leaves the running instance alone.

## Voice and privacy

- Type a command and press Enter to use text mode. Local commands work offline.
  Google searches send the query to your browser. Shortcuts run their target apps.
- **Speak** uses Windows dictation for one command. Windows may send audio to
  Microsoft. Check microphone permissions, online speech recognition and the
  speech pack for the selected language in Windows Settings. Replies use an
  installed Windows voice. If speech is unavailable, use the text field.
- Background listening is off at every launch. Enable it to listen locally for
  “Hey ADY” or “Oye Adi”. Pause until the listening cue, then speak the command.
  A wake match starts dictation. The microphone can remain active while the
  window is hidden. Uncheck the option or quit to stop it.
- Power, restart, sleep and lock requests open a confirmation dialog with **No**
  selected. Media, volume, search and configured shortcut commands act immediately.

## Commands / Comandos

| English | Español |
| --- | --- |
| What time is it? | ¿Qué hora es? |
| Tell me the date | Dime la fecha |
| Play music / hit pause | Pon música / para la música |
| Next song / previous song | Siguiente canción / canción anterior |
| Set volume to 30 | Pon el volumen a 30 |
| Increase volume by 5 | Sube el volumen 5 |
| Mute / unmute | Quita el sonido / vuelve a poner el sonido |
| Calculate 6 times 7 | Calcula seis por siete |
| Search Google Madrid | Busca en Google Madrid |
| Open Editor | Abre Editor |
| Switch to Spanish | Cambia a inglés |
| Lock the computer | Bloquea el equipo |
| Shut yourself down | Apágate |

Play and pause use the same media toggle. For **Open Editor**, create
`programs\Editor.lnk` inside the checkout. Only add shortcuts you trust.
Search, open and calculate can also ask for a second input. Use **Cancel** to
discard the prompt. Calculations support parentheses, powers, roots and basic
arithmetic. Use digits for large numbers.

## Settings and migration

The app reads the legacy `config.ini` until you change the language or Caps Lock
options. Changes go to a local `settings.ini` beside it. Remove that local file
while the app is closed to reset preferences. The former installer, SetVol
executable, online text-to-speech and separate language implementations are retired.
Use the new environment even if the old assistant was installed globally.

## Uso en español

En Windows de 64 bits, ejecuta los dos comandos de PowerShell indicados arriba.
Escribe una orden y pulsa Intro o selecciona **Hablar**. Instala el paquete de
voz correspondiente en Windows. El dictado puede enviar audio a Microsoft.
La escucha en segundo plano está desactivada al iniciar. Si la activas, di
«Oye Adi», espera la señal y da la orden. La activación se detecta localmente.
Al cerrar la ventana, la escucha puede seguir activa en la bandeja del sistema.
Desmarca la opción o elige **Salir** para detenerla.

El icono de la bandeja permite cambiar el idioma y los avisos de Bloq Mayús.
Para abrir un programa, crea un acceso directo de confianza en
`programs\Editor.lnk` y di «Abre Editor». Las órdenes de apagado, reinicio,
suspensión y bloqueo requieren confirmación.

## Development

```powershell
uv run ruff check .
uv run ruff format --check .
uv run python -m pytest -q
```

Tests run Qt offscreen and simulate recognition, media, volume and launch actions.
They do not require a live microphone. The Windows workflow repeats these checks.
Command parsing lives in `ady/commands.py`, speech in `ady/speech.py`, the UI in
`ady/desktop.py` and Windows actions in `ady/windows.py`.
