from __future__ import annotations
import re
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(backend_dir))

# pyrefly: ignore [missing-import]
from fastapi import FastAPI, Request
# pyrefly: ignore [missing-import]
from fastapi.middleware.cors import CORSMiddleware
# pyrefly: ignore [missing-import]
from fastapi.middleware.trustedhost import TrustedHostMiddleware
# pyrefly: ignore [missing-import]
from fastapi.responses import JSONResponse
# pyrefly: ignore [missing-import]
from fastapi.staticfiles import StaticFiles

from config import WORKSPACES_DIR
from routers.series import router as series_router
from routers.story import router as story_router
from routers.workspace import router as workspace_router
from routers.page import router as page_router
from routers.detection import router as detection_router
from routers.inpainting import router as inpainting_router
from routers.text import router as text_router
from routers.sfx import router as sfx_router
from routers.settings import router as settings_router
from routers.models import router as models_router
from routers.fonts import router as fonts_router
from dependencies import ModelMissing
from services import model_downloads

app = FastAPI(title="Bubblewright API")

# The editor on this computer, in a browser or in the desktop app (see main.js).
LOCAL_ORIGIN = r"https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?|app://manga"


@app.middleware("http")
async def refuse_other_websites(request: Request, call_next):
    """Any site open in the browser can send requests here, and could spend the user's API key."""
    origin = request.headers.get("origin")
    if origin and not re.fullmatch(LOCAL_ORIGIN, origin):
        return JSONResponse({"detail": "Only the editor on this computer may do this."}, 403)
    return await call_next(request)


@app.exception_handler(ModelMissing)
async def download_the_missing_model(request: Request, error: ModelMissing):
    model_downloads.start()
    detail = "Bubblewright is still downloading the models for this. Try again when it has finished."
    return JSONResponse({"detail": detail}, 503)


app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=LOCAL_ORIGIN,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SimpleCORSMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers = [h for h in headers if h[0].lower() not in (b"access-control-allow-origin", b"access-control-allow-methods", b"access-control-allow-headers")]
                headers.append((b"access-control-allow-origin", b"*"))
                headers.append((b"access-control-allow-methods", b"*"))
                headers.append((b"access-control-allow-headers", b"*"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


app.mount("/workspaces", SimpleCORSMiddleware(StaticFiles(directory=str(WORKSPACES_DIR))), name="workspaces")

app.include_router(series_router)
app.include_router(story_router)
app.include_router(workspace_router)
app.include_router(page_router)
app.include_router(detection_router)
app.include_router(inpainting_router)
app.include_router(sfx_router)
app.include_router(text_router)
app.include_router(settings_router)
app.include_router(models_router)
app.include_router(fonts_router)

if __name__ == "__main__":
    # pyrefly: ignore [missing-import]
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
