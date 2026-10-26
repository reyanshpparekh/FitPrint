"""PrintAble API and static site.

Run from the project root:
    .venv\\Scripts\\python -m uvicorn server.main:app --port 8765
then open http://127.0.0.1:8765
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from cad.library import PRESETS
from cad.specs import BUILD_PLATE_MM, DEVICES, DEVICES_BY_ID
from cad.suggest import suggest
from cad.validate import generate_design

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

app = FastAPI(title="PrintAble", version="0.1.0")


class GenerateRequest(BaseModel):
    device: str = Field(..., max_length=64)
    params: dict[str, Any] = Field(default_factory=dict)
    units: str = Field("mm", max_length=8)


class SuggestRequest(BaseModel):
    device: str = Field(..., max_length=64)
    # The saved profile, sent only for this calculation. Never stored or logged.
    profile: dict[str, Any] = Field(default_factory=dict)
    params: dict[str, Any] = Field(default_factory=dict)


def _known_device(device_id: str) -> str:
    if device_id not in DEVICES_BY_ID:
        raise HTTPException(status_code=404, detail=f"Unknown device: {device_id[:64]}")
    return device_id


@app.get("/api/devices")
def list_devices() -> dict:
    """Device definitions and parameter specs; the design form is built from these."""
    return {"devices": [d.to_dict() for d in DEVICES], "build_plate_mm": BUILD_PLATE_MM}


@app.get("/api/library")
def list_presets() -> dict:
    """Preset metadata and parameter values."""
    return {"presets": [p.to_dict() for p in PRESETS]}


@app.post("/api/generate")
def generate(req: GenerateRequest) -> dict:
    """Validate parameters, build the STL and return it with the structured checks.

    Always answers 200 with "ok" and the checks, so the form can show what to fix.
    "stl_base64" is null whenever a blocking check failed.
    """
    _known_device(req.device)
    return generate_design(req.device, req.params, req.units).to_dict()


@app.post("/api/suggest")
def suggest_sizes(req: SuggestRequest) -> dict:
    """Comfort sizes suggested from the saved profile by fixed rules (no AI)."""
    _known_device(req.device)
    return suggest(req.device, req.profile, req.params)


@app.post("/api/interpret")
def interpret() -> JSONResponse:
    """AI interpretation is a later build step; manual mode works without it."""
    return JSONResponse(
        status_code=503,
        content={"detail": "Describing a difficulty isn't connected yet. Choose a tool to continue."},
    )


# Static site last, so it never shadows the API routes
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
