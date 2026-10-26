# PrintAble

PrintAble turns a description of a daily struggle into a custom, 3D-printable assistive tool sized to the person who needs it.

Five tools: key turner, utensil handle, pen grip, jar and bottle opener, universal adaptive grip. Enter your measurements (or start from a preset), see the model on a 3D build plate, read the fit and printability checks, and download an STL.

**Not a medical device.** Consult an occupational therapist for specific needs.

New to the project? Start with `HANDOFF.md`, which covers everything built so far, the decisions behind it, and what's left.

## Run it

Needs Python 3.11 or newer (developed on 3.12) and an internet connection for the font and the 3D viewer library.

```powershell
cd C:\FitPrint
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\run.ps1
```

Then open http://127.0.0.1:8765. `run.ps1` runs:

```powershell
.\.venv\Scripts\python -m uvicorn server.main:app --host 127.0.0.1 --port 8765
```

No API key is needed. `ANTHROPIC_API_KEY` in `.env.example` is for the AI features, which aren't connected yet.

## Test it

```powershell
.\.venv\Scripts\python -m pytest
```

## How it fits together

| Path | Job |
| --- | --- |
| `cad/specs.py` | Single source of truth: every device and parameter (range, default, help, guide link). |
| `cad/templates.py` | build123d geometry for each tool. |
| `cad/validate.py` | Normalize input, build, check (walls, fit, build plate), export STL. |
| `cad/library.py` | Ten presets, run through the same pipeline. |
| `cad/suggest.py` | Rule-based comfort-size suggestions from the saved profile (no AI). |
| `server/main.py` | FastAPI routes and the static site. |
| `web/` | Plain HTML/CSS/JS pages; `viewer.js` is the Three.js build-plate viewer. |
| `tests/` | Specs, templates, validation, suggestions, API. |

### API

| Route | Does |
| --- | --- |
| `GET /api/devices` | Device and parameter specs. The design form is built from these. |
| `GET /api/library` | Presets with full parameter values. |
| `POST /api/generate` | `{device, params, units}` → `{ok, params, checks, size_mm, stl_base64, filename}`. `stl_base64` is null when a check failed. Unknown device: 404. Bad body: 422. |
| `POST /api/suggest` | `{device, profile, params}` → suggested comfort sizes with reasons. The profile isn't stored or logged. |
| `POST /api/interpret` | 503 until the AI step is built. |

Lengths are millimetres everywhere inside; inches are converted at the edge (`units: "in"`).

## Known limitations

- Default and preset sizes are starting points from published research and the build plan. None has been checked against real objects or fit-tested.
- No printed tool has been strength-tested or reviewed by an occupational therapist.
- Checks cover wall thickness, clearance and build-plate size; they can't predict print strength.
- Guide pages are outlines; each form field's help explains what to measure.
- AI features (describing a difficulty, the AI helper) aren't connected.
- The 3D viewer and the font load from CDNs, so the site needs internet access.

See `CHECKLIST.md` for build status, research sources and design notes.

## AI disclosure

This code, including the tool templates, was written with Claude Code, an AI coding assistant. The app's own AI features are not yet connected.

## Credits

- Atkinson Hyperlegible typeface, Braille Institute (SIL Open Font License 1.1)
- Three.js (MIT)
- build123d (Apache 2.0) on Open CASCADE Technology via OCP (LGPL 2.1)
- FastAPI, Pydantic (MIT); Uvicorn (BSD)
- pytest (MIT), HTTPX (BSD) for tests
