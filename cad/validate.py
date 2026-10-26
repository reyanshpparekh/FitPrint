"""Input normalization, fit and printability checks, and STL export.

generate_design() is the single pipeline used by the API, the presets and the
tests: normalize -> build geometry -> check -> export. A design with any
"failed" check never gets an STL.
"""

from __future__ import annotations

import math
import os
import struct
import tempfile
import threading
from dataclasses import dataclass
from functools import lru_cache

import build123d as bd

from cad.specs import (
    BUILD_PLATE_MM, CLEARANCE_LOOSE_MM, CLEARANCE_TIGHT_MM, MIN_WALL_FAIL_MM, MIN_WALL_WARN_MM,
    Device, get_device,
)
from cad.templates import TEMPLATES

MM_PER_INCH = 25.4
STATUSES = ("passed", "adjusted", "needs_attention", "failed")

# OpenCascade is not safe to drive from several threads at once
_CAD_LOCK = threading.Lock()


@dataclass
class Check:
    id: str
    name: str
    status: str
    message: str
    value: float | None = None
    limit: float | None = None
    unit: str | None = None

    def to_dict(self) -> dict:
        data = {"id": self.id, "name": self.name, "status": self.status, "message": self.message}
        for key in ("value", "limit", "unit"):
            if getattr(self, key) is not None:
                data[key] = getattr(self, key)
        return data


@dataclass
class DesignResult:
    device: str
    params: dict
    checks: list[Check]
    ok: bool
    size_mm: tuple[float, float, float] | None = None
    stl: bytes | None = None
    filename: str | None = None

    def to_dict(self, include_stl: bool = True) -> dict:
        import base64
        data = {
            "device": self.device,
            "ok": self.ok,
            "params": self.params,
            "checks": [c.to_dict() for c in self.checks],
            "size_mm": list(self.size_mm) if self.size_mm else None,
            "filename": self.filename,
        }
        if include_stl:
            data["stl_base64"] = base64.b64encode(self.stl).decode("ascii") if self.stl else None
        return data


def _fmt(value: float) -> str:
    return f"{value:g}" if abs(value - round(value, 2)) < 1e-9 else f"{value:.2f}"


def normalize(device: Device, raw: dict | None, units: str = "mm") -> tuple[dict, list[Check]]:
    """Turn untrusted input into millimetre parameters, with a check for every problem.

    Fit-critical values are never changed: a bad one fails. Other lengths outside
    their range are brought into range and reported as adjusted.
    """
    raw = raw if isinstance(raw, dict) else {}
    checks: list[Check] = []
    params: dict = {}

    if units not in ("mm", "in"):
        checks.append(Check("units", "Units", "failed",
                            f"Units must be mm or in, not {str(units)[:20]!r}."))
        units = "mm"
    scale = MM_PER_INCH if units == "in" else 1.0

    for p in device.params:
        cid = f"param:{p.id}"
        if p.kind == "choice":
            value = raw.get(p.id, p.default)
            allowed = [c.value for c in p.choices]
            if value not in allowed:
                labels = ", ".join(c.label for c in p.choices)
                checks.append(Check(cid, p.label, "failed", f"{p.label}: choose one of {labels}."))
                params[p.id] = p.default
            else:
                params[p.id] = value
            continue

        if p.id not in raw or raw[p.id] is None:
            if p.fit_critical:
                checks.append(Check(cid, p.label, "failed",
                                    f"{p.label} is missing. {p.fix_hint}".strip()))
                params[p.id] = p.default
            else:
                params[p.id] = p.default
            continue

        value = raw[p.id]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            checks.append(Check(cid, p.label, "failed", f"{p.label} must be a number."))
            params[p.id] = p.default
            continue
        if not math.isfinite(value):
            checks.append(Check(cid, p.label, "failed", f"{p.label} must be a real number."))
            params[p.id] = p.default
            continue

        mm = float(value) * scale
        if p.minimum <= mm <= p.maximum:
            params[p.id] = round(mm, 4)
            continue

        bounds = f"between {_fmt(p.minimum)} and {_fmt(p.maximum)} mm"
        if p.fit_critical:
            checks.append(Check(cid, p.label, "failed",
                                f"{p.label} must be {bounds}. {p.fix_hint}".strip(),
                                value=round(mm, 2), limit=p.maximum if mm > p.maximum else p.minimum,
                                unit="mm"))
            params[p.id] = p.default
        else:
            clamped = min(max(mm, p.minimum), p.maximum)
            checks.append(Check(cid, p.label, "adjusted",
                                f"{p.label} changed from {_fmt(round(mm, 2))} to {_fmt(clamped)} mm, "
                                f"the {'largest' if mm > p.maximum else 'smallest'} this tool supports.",
                                value=clamped, limit=clamped, unit="mm"))
            params[p.id] = clamped

    return params, checks


def _stl_bytes(shape: bd.Part) -> bytes:
    fd, path = tempfile.mkstemp(suffix=".stl")
    os.close(fd)
    try:
        bd.export_stl(shape, path, tolerance=0.02, angular_tolerance=0.15)
        with open(path, "rb") as f:
            return f.read()
    finally:
        os.remove(path)


def stl_triangle_count(data: bytes) -> int:
    if len(data) < 84:
        return 0
    (count,) = struct.unpack_from("<I", data, 80)
    return count if len(data) == 84 + 50 * count else 0


@lru_cache(maxsize=64)
def _build(device_id: str, frozen_params: tuple) -> tuple:
    """Build geometry and STL (cached: identical requests return instantly)."""
    params = dict(frozen_params)
    with _CAD_LOCK:
        result = TEMPLATES[device_id](params)
        shape = result.shape
        valid = bool(shape.is_valid) and shape.volume > 0
        bbox = shape.bounding_box().size
        size = (round(bbox.X, 1), round(bbox.Y, 1), round(bbox.Z, 1))
        stl = _stl_bytes(shape) if valid else b""
    return result, valid, size, stl


def generate_design(device_id: str, raw_params: dict | None, units: str = "mm") -> DesignResult:
    """Validate, build, check and export one design. Raises KeyError for an unknown device."""
    device = get_device(device_id)
    params, checks = normalize(device, raw_params, units)

    if any(c.status == "failed" for c in checks):
        checks.append(Check("generation", "Design", "failed",
                            "The design wasn't built. Fix the measurements marked above."))
        return DesignResult(device.id, params, checks, ok=False)

    if not any(c.id.startswith("param:") for c in checks):
        checks.insert(0, Check("inputs", "Measurements", "passed", "All measurements are within range."))

    try:
        result, valid, size, stl = _build(device.id, tuple(sorted(params.items())))
    except Exception:
        checks.append(Check("geometry", "Shape", "failed",
                            "The shape couldn't be built with these sizes. Try changing the last value you edited."))
        return DesignResult(device.id, params, checks, ok=False)

    checks.append(Check("geometry", "Shape", "passed" if valid else "failed",
                        "A solid, closed shape that slicers can print." if valid
                        else "The shape came out broken. Try changing the last value you edited."))

    # Thinnest wall
    wall_name, wall = min(result.walls.items(), key=lambda kv: kv[1])
    wall = round(wall, 2)
    if wall < MIN_WALL_FAIL_MM:
        status, msg = "failed", (f"The wall {wall_name} is only {_fmt(wall)} mm, too thin to print reliably. "
                                 f"It needs at least {_fmt(MIN_WALL_FAIL_MM)} mm.")
    elif wall < MIN_WALL_WARN_MM:
        status, msg = "needs_attention", (f"The wall {wall_name} is {_fmt(wall)} mm. It should print, but "
                                          f"{_fmt(MIN_WALL_WARN_MM)} mm or more is stronger.")
    else:
        status, msg = "passed", f"Thinnest wall {_fmt(wall)} mm ({wall_name})."
    checks.append(Check("walls", "Wall strength", status, msg, value=wall, limit=MIN_WALL_WARN_MM, unit="mm"))

    # Interface clearance
    if "clearance" in params:
        c = params["clearance"]
        if c < CLEARANCE_TIGHT_MM:
            checks.append(Check("clearance", "Fit", "needs_attention",
                                f"Clearance {_fmt(c)} mm may be too tight on many printers. Try a test print first.",
                                value=c, limit=CLEARANCE_TIGHT_MM, unit="mm"))
        elif c > CLEARANCE_LOOSE_MM:
            checks.append(Check("clearance", "Fit", "needs_attention",
                                f"Clearance {_fmt(c)} mm may be loose, so the object could wobble or slip out.",
                                value=c, limit=CLEARANCE_LOOSE_MM, unit="mm"))
        else:
            checks.append(Check("clearance", "Fit", "passed",
                                f"{_fmt(c)} mm clearance around your object.", value=c, unit="mm"))

    for adj in result.adjustments:
        checks.append(Check(f"adjusted:{adj.id}", adj.name, "adjusted", adj.message,
                            value=adj.value, limit=adj.limit, unit="mm"))
    for nid, name, status, message in result.notes:
        checks.append(Check(nid, name, status, message))

    # Build plate
    largest = max(size)
    dims = f"{_fmt(size[0])} × {_fmt(size[1])} × {_fmt(size[2])} mm"
    if largest <= BUILD_PLATE_MM:
        checks.append(Check("build_plate", "Build plate", "passed",
                            f"Fits a {_fmt(BUILD_PLATE_MM)} mm build plate ({dims}).",
                            value=largest, limit=BUILD_PLATE_MM, unit="mm"))
    else:
        checks.append(Check("build_plate", "Build plate", "failed",
                            f"At {dims}, it's {_fmt(round(largest - BUILD_PLATE_MM, 1))} mm too big for a "
                            f"{_fmt(BUILD_PLATE_MM)} mm build plate. Make it smaller, for example a shorter handle.",
                            value=largest, limit=BUILD_PLATE_MM, unit="mm"))

    # Export
    triangles = stl_triangle_count(stl)
    checks.append(Check("export", "Print file", "passed" if triangles else "failed",
                        f"STL file ready ({triangles:,} triangles)." if triangles
                        else "The print file couldn't be created."))

    ok = not any(c.status == "failed" for c in checks)
    filename = f"printable-{device.id.replace('_', '-')}.stl"
    return DesignResult(device.id, params, checks, ok, size, stl if ok else None, filename if ok else None)
