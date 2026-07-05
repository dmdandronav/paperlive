"""PAPERLIVE API: sketch in, validated scene graph out."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .samples import get_sample, list_samples, load_scene
from .schema import SceneParseError
from .vision import MockVision, get_provider

logger = logging.getLogger("paperlive")

MAX_IMAGE_BYTES = 8 * 1024 * 1024
ALLOWED_MEDIA_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}

app = FastAPI(title="PAPERLIVE", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "mode": "mock" if isinstance(get_provider(), MockVision) else "claude"}


@app.get("/api/samples")
def samples() -> list[dict]:
    return list_samples()


@app.get("/api/samples/{name}/image")
def sample_image(name: str) -> FileResponse:
    sample = get_sample(name)
    if sample is None:
        return _error(404, f"unknown sample {name!r}")
    return FileResponse(sample.image_path, media_type="image/svg+xml")


@app.post("/api/analyze")
async def analyze(request: Request):
    content_type = request.headers.get("content-type", "")

    if content_type.startswith("application/json"):
        try:
            body = await request.json()
        except ValueError:
            return _error(400, "request body is not valid JSON")
        return _analyze_sample(body.get("sample"))

    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        sample_name = form.get("sample")
        if isinstance(sample_name, str) and sample_name:
            return _analyze_sample(sample_name)
        upload = form.get("image")
        if upload is None or isinstance(upload, str):
            return _error(400, "multipart request needs an 'image' file or 'sample' field")
        return await _analyze_upload(upload)

    return _error(415, "send multipart/form-data with an image, or JSON {\"sample\": name}")


def _analyze_sample(name: object):
    if not isinstance(name, str) or not name:
        return _error(400, "missing 'sample' name")
    sample = get_sample(name)
    if sample is None:
        return _error(404, f"unknown sample {name!r}")
    return {"scene": load_scene(sample).model_dump(), "source": "sample"}


async def _analyze_upload(upload):
    media_type = upload.content_type or "image/png"
    if media_type not in ALLOWED_MEDIA_TYPES:
        return _error(415, f"unsupported image type {media_type!r}")
    image_bytes = await upload.read()
    if not image_bytes:
        return _error(400, "uploaded image is empty")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        return _error(413, "image larger than 8 MB")

    provider = get_provider()
    try:
        scene = provider.analyze_image(image_bytes, media_type)
    except SceneParseError as exc:
        logger.warning("vision output rejected after repair: %s", exc)
        return JSONResponse(
            status_code=422,
            content={"detail": str(exc), "raw": exc.raw_text},
        )
    return {"scene": scene.model_dump(), "source": "vision"}


def _error(status: int, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail})
