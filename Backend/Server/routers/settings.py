"""Translation settings. Keys can be saved and deleted here, but never read back."""

# pyrefly: ignore [missing-import]
from fastapi import APIRouter, HTTPException

import dependencies
from models import ApiKeyPayload, TranslationPreferencesPayload
from translation import settings, usage

router = APIRouter(prefix="/api/settings/translation")


@router.get("")
def get_settings():
    return settings.describe()


@router.get("/usage")
def get_usage():
    return {"month": usage.this_month(), "recent": usage.recent()}


@router.put("")
def save_preferences(payload: TranslationPreferencesPayload):
    try:
        settings.save_preferences(payload.model, payload.send_image, payload.half_price)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return settings.describe()


@router.put("/key")
def save_key(payload: ApiKeyPayload):
    if not payload.api_key.strip():
        raise HTTPException(status_code=400, detail="Paste an API key first.")
    try:
        settings.save_key(payload.api_key)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return settings.describe()


@router.delete("/key")
def delete_key():
    settings.save_key("")
    return settings.describe()


@router.delete("/env-key")
def delete_env_key():
    try:
        settings.delete_env_key()
    except (ValueError, OSError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return settings.describe()


@router.post("/test")
def test_key():
    """Ask the chosen model for one word, to see whether the key works with it."""
    try:
        dependencies.get_manga_translator().check()
    except Exception as e:
        return {"ok": False, "message": str(e)}
    return {"ok": True, "message": f"The key works with {settings.load().model}."}
