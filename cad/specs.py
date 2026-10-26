"""Single source of truth for PrintAble's devices and their parameters.

Every form field, slider, validation message, preset and profile suggestion is
built from these definitions. All lengths are millimetres; inches are converted
only at the edges (the web form).

Starting values come from published research where it exists (see README and
the research notes in CHECKLIST.md). They are starting points, not values that
have been fit-tested on real objects.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

GUIDES = "guides.html"
BUILD_PLATE_MM = 200.0

# Provisional printability limits (plan section 3). Tune per printer/material.
MIN_WALL_FAIL_MM = 1.2      # thinner than three 0.4 mm perimeters: too weak to print reliably
MIN_WALL_WARN_MM = 2.0      # plan's provisional minimum for parts that take force
CLEARANCE_TIGHT_MM = 0.2    # below this many printers fuse or bind the fit
CLEARANCE_LOOSE_MM = 0.6    # above this the object may wobble or slip out


@dataclass(frozen=True)
class Choice:
    value: str
    label: str


@dataclass(frozen=True)
class Param:
    id: str
    label: str
    help: str
    guide: str
    kind: Literal["length", "choice"] = "length"
    minimum: float | None = None
    maximum: float | None = None
    default: float | str = 0.0
    step: float | None = None
    # Fit-critical values describe the user's object. They are never changed
    # automatically (no clamping, no profile suggestions).
    fit_critical: bool = False
    # Short hint appended to range errors, e.g. "Measure the widest part of the key."
    fix_hint: str = ""
    choices: tuple[Choice, ...] = ()

    def to_dict(self) -> dict:
        data = {
            "id": self.id,
            "label": self.label,
            "help": self.help,
            "guide": self.guide,
            "kind": self.kind,
            "default": self.default,
            "fit_critical": self.fit_critical,
            "fix_hint": self.fix_hint,
        }
        if self.kind == "length":
            data.update(unit="mm", min=self.minimum, max=self.maximum, step=self.step)
        else:
            data["choices"] = [{"value": c.value, "label": c.label} for c in self.choices]
        return data


@dataclass(frozen=True)
class Device:
    id: str
    name: str
    summary: str
    params: tuple[Param, ...] = field(default_factory=tuple)

    def param(self, param_id: str) -> Param:
        for p in self.params:
            if p.id == param_id:
                return p
        raise KeyError(param_id)

    def defaults(self) -> dict[str, float | str]:
        return {p.id: p.default for p in self.params}

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "summary": self.summary,
            "params": [p.to_dict() for p in self.params],
        }


def _clearance(guide: str) -> Param:
    return Param(
        id="clearance",
        label="Fit clearance",
        help="Extra space around your object so it slides in. 0.3 mm suits most printers. "
             "Increase it if the print is too tight, decrease it if it's loose.",
        guide=guide,
        minimum=0.1, maximum=1.0, default=0.3, step=0.05,
        fit_critical=True,
        fix_hint="Try 0.3 mm, then adjust after a test print.",
    )


def _edge(guide: str, maximum: float, default: float) -> Param:
    return Param(
        id="edge_radius",
        label="Edge rounding",
        help="How rounded the outside edges are. Rounder edges are kinder to sore hands.",
        guide=guide,
        minimum=0.0, maximum=maximum, default=default, step=0.5,
    )


_MK = f"{GUIDES}#measure-key-turner"
_MU = f"{GUIDES}#measure-utensil-handle"
_MP = f"{GUIDES}#measure-pen-grip"
_MJ = f"{GUIDES}#measure-jar-opener"
_MG = f"{GUIDES}#measure-universal-grip"

DEVICES: tuple[Device, ...] = (
    Device(
        id="key_turner",
        name="Key turner",
        summary="A wide lever that holds your key, so you turn it with your whole hand and less force.",
        params=(
            Param("key_head_width", "Key head width",
                  "Measure across the widest part of the key's head, the part you normally hold.",
                  _MK, minimum=15, maximum=40, default=28, step=0.5, fit_critical=True,
                  fix_hint="Measure the widest part of the key."),
            Param("key_head_height", "Key head height",
                  "Measure from the shoulder, where the blade starts, to the top of the key head.",
                  _MK, minimum=10, maximum=40, default=24, step=0.5, fit_critical=True,
                  fix_hint="Measure from the start of the blade to the top of the key."),
            Param("key_thickness", "Key thickness",
                  "The thickness of the key head. Most house keys are about 2 to 2.5 mm.",
                  _MK, minimum=1.5, maximum=4.0, default=2.3, step=0.1, fit_critical=True,
                  fix_hint="Most house keys are 2 to 2.5 mm thick."),
            _clearance(_MK),
            Param("lever_length", "Lever width",
                  "Total width of the handle. Wider gives more leverage, so turning takes less force, "
                  "but needs more room around the lock.",
                  _MK, minimum=50, maximum=180, default=90, step=5),
            Param("body_height", "Handle height",
                  "How tall the handle is, from the key blade to the top edge.",
                  _MK, minimum=40, maximum=120, default=55, step=1),
            Param("body_thickness", "Handle thickness",
                  "How thick the handle is. Thicker is easier to grip but bulkier on a key ring.",
                  _MK, minimum=8, maximum=30, default=14, step=0.5),
            _edge(_MK, 6, 3),
            Param("screw_hole", "Screw to hold the key",
                  "A hole for an M3 screw through the key's ring hole holds the key in place. "
                  "Line the key's hole up with it before tightening.",
                  _MK, kind="choice", default="m3",
                  choices=(Choice("m3", "M3 screw hole"), Choice("none", "No hole (glue or friction fit)"))),
        ),
    ),
    Device(
        id="utensil_handle",
        name="Utensil handle",
        summary="A thicker, rounded grip that slips over a fork or spoon handle.",
        params=(
            Param("utensil_width", "Utensil handle width",
                  "Measure across the wide, flat side of the fork or spoon handle where your hand goes.",
                  _MU, minimum=6, maximum=25, default=12, step=0.5, fit_critical=True,
                  fix_hint="Measure the widest side of the handle."),
            Param("utensil_thickness", "Utensil handle thickness",
                  "Measure the thin side of the handle, edge to edge.",
                  _MU, minimum=1.5, maximum=10, default=3.5, step=0.1, fit_critical=True,
                  fix_hint="Measure the thin edge of the handle."),
            _clearance(_MU),
            Param("grip_diameter", "Grip size",
                  "How thick the new grip is. In a study of people with rheumatoid arthritis, most chose "
                  "a 38 mm handle over a 25 mm one, and thicker handles needed less finger bending.",
                  _MU, minimum=20, maximum=50, default=35, step=1),
            Param("grip_shape", "Grip shape",
                  "Round turns easily in the hand. Oval stops the utensil rotating and shows which way is up.",
                  _MU, kind="choice", default="round",
                  choices=(Choice("round", "Round"), Choice("oval", "Oval"))),
            Param("grip_length", "Grip length",
                  "How long the grip is. Longer grips suit bigger hands.",
                  _MU, minimum=50, maximum=150, default=100, step=5),
            _edge(_MU, 8, 3),
        ),
    ),
    Device(
        id="pen_grip",
        name="Pen grip",
        summary="A wider grip that slides over a pen or pencil.",
        params=(
            Param("pen_diameter", "Pen diameter",
                  "Measure across the pen where you hold it. Most pens and pencils are 7 to 10 mm.",
                  _MP, minimum=6, maximum=16, default=9, step=0.1, fit_critical=True,
                  fix_hint="Measure across the pen where your fingers go."),
            _clearance(_MP),
            Param("grip_diameter", "Grip size",
                  "How thick the grip is. Grips around 18 to 20 mm are often used to reduce fatigue; "
                  "go larger if pinching is hard.",
                  _MP, minimum=14, maximum=40, default=22, step=0.5),
            Param("grip_shape", "Grip shape",
                  "Three-sided grips guide your fingers into place and stop the pen rolling.",
                  _MP, kind="choice", default="round",
                  choices=(Choice("round", "Round"), Choice("triangle", "Three-sided"))),
            Param("grip_length", "Grip length",
                  "How long the grip is along the pen.",
                  _MP, minimum=30, maximum=100, default=45, step=1),
            _edge(_MP, 6, 2),
        ),
    ),
    Device(
        id="jar_opener",
        name="Jar and bottle opener",
        summary="A cap that wedges onto a lid, with a long handle that does the twisting.",
        params=(
            Param("lid_diameter", "Lid diameter",
                  "Measure across the outside of the lid at its widest. Common jar lids are 53, 58, 63, "
                  "70 and 82 mm; bottle caps are often 28 to 38 mm.",
                  _MJ, minimum=25, maximum=100, default=70, step=0.5, fit_critical=True,
                  fix_hint="Measure across the outside of the lid."),
            Param("fit_range", "Fit range",
                  "The inside is slightly tapered so it wedges onto the lid. This is how much smaller or "
                  "bigger a lid can be and still grip.",
                  _MJ, minimum=1, maximum=6, default=3, step=0.5, fit_critical=True,
                  fix_hint="3 mm suits most lids."),
            Param("ring_height", "Grip depth",
                  "How far the opener reaches down over the lid. Match the height of the lid's side.",
                  _MJ, minimum=8, maximum=25, default=12, step=0.5, fit_critical=True,
                  fix_hint="Measure the height of the lid's side."),
            Param("ring_wall", "Ring wall thickness",
                  "Thickness of the ring around the lid. Thicker is stronger.",
                  _MJ, minimum=3, maximum=10, default=5, step=0.5),
            Param("handle_length", "Handle length",
                  "Length of the handle beyond the ring. A longer handle gives more leverage, "
                  "so the lid needs less force to turn.",
                  _MJ, minimum=60, maximum=180, default=100, step=5),
            Param("handle_width", "Grip size",
                  "How wide the handle is where you hold it.",
                  _MJ, minimum=20, maximum=45, default=30, step=1),
            Param("handle_thickness", "Handle thickness",
                  "How thick the handle is. Thicker is stiffer and fuller in the hand.",
                  _MJ, minimum=10, maximum=30, default=14, step=0.5),
            Param("hand", "Hand you'll turn it with",
                  "Puts a thumb rest on the side that suits the hand you turn with.",
                  _MJ, kind="choice", default="right",
                  choices=(Choice("right", "Right hand"), Choice("left", "Left hand"))),
        ),
    ),
    Device(
        id="universal_grip",
        name="Universal adaptive grip",
        summary="A thicker handle that fits onto toothbrushes, pens, paintbrushes and utensils.",
        params=(
            Param("tool_diameter", "Tool diameter",
                  "Measure across the handle of the toothbrush, brush or utensil where the grip will sit. "
                  "For flat handles, measure the widest side.",
                  _MG, minimum=4, maximum=25, default=12, step=0.1, fit_critical=True,
                  fix_hint="Measure across the handle where the grip will sit."),
            _clearance(_MG),
            Param("handle_diameter", "Handle thickness",
                  "How thick the grip is. About 35 mm is the most comfortable size for many adults; "
                  "go thicker if bending your fingers is hard.",
                  _MG, minimum=20, maximum=50, default=35, step=1),
            Param("grip_length", "Grip length",
                  "How long the grip is. Longer grips suit bigger hands.",
                  _MG, minimum=50, maximum=150, default=100, step=5),
            Param("ergonomic_shape", "Ergonomic shape",
                  "Round is simplest. Oval stops the grip rolling. Contoured narrows in the middle "
                  "so your fingers settle into place.",
                  _MG, kind="choice", default="round",
                  choices=(Choice("round", "Round"), Choice("oval", "Oval"), Choice("contoured", "Contoured"))),
            Param("orientation", "Attachment orientation",
                  "Which way the tool points out of the grip. Angled can make reaching easier, "
                  "for example the back teeth when brushing.",
                  _MG, kind="choice", default="straight",
                  choices=(Choice("straight", "Straight"), Choice("angled", "Angled 45°"),
                           Choice("perpendicular", "Sideways 90°"))),
            Param("socket_depth", "Socket depth",
                  "How far the tool goes into the grip when it's angled or sideways. "
                  "Straight grips have a hole all the way through.",
                  _MG, minimum=15, maximum=80, default=40, step=1),
        ),
    ),
)

DEVICES_BY_ID: dict[str, Device] = {d.id: d for d in DEVICES}


def get_device(device_id: str) -> Device:
    try:
        return DEVICES_BY_ID[device_id]
    except KeyError:
        raise KeyError(f"Unknown device: {device_id}") from None


def validate_specs(devices: tuple[Device, ...] = DEVICES) -> list[str]:
    """Return a list of problems in the spec definitions themselves (empty when sound)."""
    problems: list[str] = []
    seen_devices: set[str] = set()
    for device in devices:
        if device.id in seen_devices:
            problems.append(f"Duplicate device id: {device.id}")
        seen_devices.add(device.id)
        seen_params: set[str] = set()
        for p in device.params:
            where = f"{device.id}.{p.id}"
            if p.id in seen_params:
                problems.append(f"Duplicate parameter id: {where}")
            seen_params.add(p.id)
            if not p.label or not p.help or not p.guide:
                problems.append(f"Missing label, help or guide: {where}")
            if p.kind == "length":
                if p.minimum is None or p.maximum is None or p.step is None:
                    problems.append(f"Length without min, max or step: {where}")
                    continue
                values = (p.minimum, p.maximum, p.step)
                if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values):
                    problems.append(f"Non-finite bounds: {where}")
                    continue
                if p.minimum >= p.maximum:
                    problems.append(f"Minimum not below maximum: {where}")
                if p.step <= 0:
                    problems.append(f"Step must be positive: {where}")
                if not isinstance(p.default, (int, float)) or not (p.minimum <= p.default <= p.maximum):
                    problems.append(f"Default outside bounds: {where}")
            elif p.kind == "choice":
                values = [c.value for c in p.choices]
                if len(values) < 2:
                    problems.append(f"Choice needs at least two options: {where}")
                if len(set(values)) != len(values):
                    problems.append(f"Duplicate choice values: {where}")
                if p.default not in values:
                    problems.append(f"Default is not one of the choices: {where}")
            else:
                problems.append(f"Unknown kind {p.kind!r}: {where}")
    return problems
