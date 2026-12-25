"""Counts the tokens spent on this computer, so users can see what translating costs them."""

from __future__ import annotations

import json
import os
import threading
from datetime import date, datetime

from . import settings

_lock = threading.Lock()
MAX_LOGGED = 100


def _file():
    return settings.settings_file().with_name("usage.json")


def _load() -> dict:
    try:
        months = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return months if isinstance(months, dict) else {}


def _save(months: dict) -> None:
    path = _file()
    draft = path.with_suffix(".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(json.dumps(months, indent=2), encoding="utf-8")
        os.replace(draft, path)
    except OSError as e:
        print(f"Could not save the usage: {e}")  # not worth losing a paid translation over


def cost(model: str, tokens_in: int, tokens_out: int, half_price: bool) -> float | None:
    """US dollars on a paid key, or None if the model's price is not known."""
    price = settings.find_model(model)
    if not price:
        return None
    dollars = (tokens_in * price["input_price"] + tokens_out * price["output_price"]) / 1e6
    return dollars / 2 if half_price else dollars


def record(model: str, tokens_in: int, tokens_out: int, half_price: bool) -> dict:
    """Add one request to this month's total. Output includes any hidden thinking."""
    dollars = cost(model, tokens_in, tokens_out, half_price)
    with _lock:
        months = _load()
        month = months.setdefault(date.today().strftime("%Y-%m"), {})
        for name, amount in {
            "requests": 1,
            "tokens": tokens_in + tokens_out,
            "dollars": dollars or 0,
            "requests_without_price": int(dollars is None),
        }.items():
            month[name] = month.get(name, 0) + amount
        _save(months)
    return {"tokens": tokens_in + tokens_out, "dollars": dollars, "half_price": half_price}


def this_month() -> dict:
    empty = {"requests": 0, "tokens": 0, "dollars": 0, "requests_without_price": 0}
    return empty | _load().get(date.today().strftime("%Y-%m"), {})


def log(**translation) -> None:
    """Remember what a finished translation was for. `record` has counted its cost already."""
    entry = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), **translation}
    with _lock:
        months = _load()
        months["recent"] = [entry, *months.get("recent", [])][:MAX_LOGGED]
        _save(months)


def recent() -> list[dict]:
    """The latest translations, newest first."""
    return _load().get("recent", [])
