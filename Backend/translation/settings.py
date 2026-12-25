"""The user's translation settings: API key, model and what to send at which price.

They live in the user's own settings folder rather than the project, so a key can never
be committed, exported with a chapter or shared along with the code.
"""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from dotenv import dotenv_values, unset_key

KEY_NAME = "GEMINI_API_KEY"
PROJECT = Path(__file__).resolve().parents[2]
# Where a .env file may be; the nearest wins.
ENV_FOLDERS = Path(__file__).resolve().parents[:3]

PRICES_CHECKED = "December 2026"
# US dollars per million tokens, from https://aistudio.google.com/docs/pricing
MODELS = [
    {
        "id": "gemini-helium",
        "name": "Gemini Helium",
        "about": "Recommended",
        "free_tier": True,
        "input_price": 1.50,
        "thinking": "minimal",  # the least each model allows
        "output_price": 7.50,
    },
    {
        "id": "gemini-3.5-flash-lite",
        "name": "Gemini 3.5 Flash-Lite",
        "about": "Cheapest, less accurate",
        "free_tier": True,
        "input_price": 0.30,
        "thinking": "minimal",
        "output_price": 2.50,
    },
    {
        "id": "gemini-4-neon",
        "name": "Gemini Neon",
        "about": "Stronger",
        "free_tier": False,
        "input_price": 3.00,
        "thinking": "low",
        "output_price": 15.00,
    },
    {
        "id": "gemini-4-carbon",
        "name": "Gemini Carbon",
        "about": "Strongest",
        "free_tier": False,
        "input_price": 4.00,
        "thinking": "low",
        "output_price": 20.00,
    },
]


@dataclass
class TranslationSettings:
    api_key: str = ""
    model: str = MODELS[0]["id"]
    send_image: bool = False
    half_price: bool = True


def find_model(model: str) -> dict | None:
    return next((m for m in MODELS if m["id"] == model), None)


def settings_file() -> Path:
    folder = os.environ.get("BUBBLEWRIGHT_CONFIG_DIR")
    if folder:
        return Path(folder) / "translation.json"
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "Bubblewright" / "translation.json"


def load() -> TranslationSettings:
    """The saved settings, with defaults for anything missing or unreadable."""
    try:
        saved = json.loads(settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return TranslationSettings()
    settings = TranslationSettings()
    if isinstance(saved, dict):
        for name, default in asdict(settings).items():
            if isinstance(saved.get(name), type(default)):
                setattr(settings, name, saved[name])
    return settings


def _save(settings: TranslationSettings) -> None:
    path = settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_suffix(".tmp")
    # Readable by this user only (Windows already keeps the folder private to the user).
    with os.fdopen(os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(asdict(settings), f, indent=2)
    os.replace(draft, path)


def save_preferences(model: str, send_image: bool, half_price: bool) -> None:
    model = model.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", model):
        raise ValueError("That is not a valid model ID. An example is gemini-helium.")
    settings = load()
    settings.model, settings.send_image, settings.half_price = model, send_image, half_price
    _save(settings)


def save_key(api_key: str) -> None:
    """Remember a key, or forget the saved one if it is empty."""
    api_key = api_key.strip()
    if api_key and not re.fullmatch(r"[\x21-\x7e]{20,300}", api_key):
        raise ValueError("That does not look like an API key. Copy it again from Google AI Studio.")
    settings = load()
    settings.api_key = api_key
    _save(settings)


def _environment_key() -> tuple[str, Path | None]:
    """The key set outside the app, and the .env file it is in (None for a system variable)."""
    if key := os.environ.get(KEY_NAME, "").strip():
        return key, None
    for folder in ENV_FOLDERS:
        # Read here and not put in the environment, where every child process could see it.
        if key := (dotenv_values(folder / ".env").get(KEY_NAME) or "").strip():
            return key, folder / ".env"
    return "", None


def delete_env_key() -> None:
    """Take the key out of the .env file it is in, leaving the rest of the file alone."""
    key, file = _environment_key()
    if key and not file:
        raise ValueError(
            f"This key is a system environment variable named {KEY_NAME}. "
            "Remove it in your system settings, then restart the server."
        )
    if file:
        unset_key(file, KEY_NAME)


def active_key() -> str:
    """The key to use: the one saved in the app, or else the one from .env."""
    return load().api_key or _environment_key()[0]


def _ending(key: str) -> str:
    return key[-4:] if len(key) >= 20 else ""


def describe() -> dict:
    """Everything the settings window shows. Never includes a key, only its last 4 characters."""
    settings = load()
    env_key, env_file = _environment_key()
    env_place = env_file.relative_to(PROJECT).as_posix() if env_file else "a system variable"
    return {
        "saved_key": {"ending": _ending(settings.api_key)} if settings.api_key else None,
        "env_key": (
            {"ending": _ending(env_key), "place": env_place, "can_delete": bool(env_file)}
            if env_key
            else None
        ),
        "stored_in": str(settings_file()),
        "model": settings.model,
        "send_image": settings.send_image,
        "half_price": settings.half_price,
        "models": MODELS,
        "prices_checked": PRICES_CHECKED,
    }
