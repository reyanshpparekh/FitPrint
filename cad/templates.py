"""Parameterized build123d geometry for PrintAble's devices.

Each template takes normalized millimetre parameters (see cad.validate) and
returns a TemplateResult: the solid in its print orientation (resting on Z = 0),
the thinnest walls it measured, and any adjustments it had to make.

Design notes, with sources, are in CHECKLIST.md under "Template research".
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import build123d as bd

# Fixed design constants (not user parameters)
KEY_SCREW_DIAMETER = 3.4      # clearance hole for an M3 screw
KEY_SCREW_FROM_TOP = 6.0      # key ring holes usually sit about 5 to 7 mm below the top of the head
JAR_TOP_PLATE = 3.0           # cap plate that presses on the lid
JAR_TOOTH_DEPTH = 0.8         # grip ridges inside the cap
JAR_TOOTH_PITCH = 6.0         # roughly one ridge every 6 mm of circumference
JAR_THUMB_RADIUS = 12.0       # thumb rest scoop
JAR_THUMB_DEPTH = 3.0
GRIP_BOSS_WALL = 3.0          # wall around an angled socket
GRIP_END_WALL = 4.0           # material above a sideways hole
OVAL_RATIO = 0.75             # minor / major axis for oval grips


@dataclass
class Adjustment:
    id: str
    name: str
    message: str
    value: float
    limit: float


@dataclass
class TemplateResult:
    shape: bd.Part
    # Thinnest walls by name, in mm (used by the wall check)
    walls: dict[str, float]
    adjustments: list[Adjustment] = field(default_factory=list)
    # Extra device-specific checks: (id, name, status, message)
    notes: list[tuple[str, str, str, str]] = field(default_factory=list)


def _fillet_safely(part: bd.Part, edges, requested: float, cap: float,
                   adjustments: list[Adjustment]) -> bd.Part:
    """Round edges, shrinking the radius if the geometry can't take the request."""
    radius = min(requested, cap)
    if radius < 0.3:
        if requested >= 0.3:
            adjustments.append(Adjustment(
                "edge_radius", "Edge rounding",
                f"Edge rounding removed: this part is too thin for {requested:g} mm rounding.",
                0.0, requested))
        return part
    while radius >= 0.3:
        try:
            rounded = bd.fillet(edges, radius)
            if rounded.is_valid:
                if radius < requested - 1e-6:
                    adjustments.append(Adjustment(
                        "edge_radius", "Edge rounding",
                        f"Edge rounding reduced from {requested:g} mm to {radius:.1f} mm so it fits this size.",
                        round(radius, 2), requested))
                return rounded
        except Exception:  # OCC raises various errors when a fillet can't be built
            pass
        radius *= 0.75
    adjustments.append(Adjustment(
        "edge_radius", "Edge rounding",
        "Edge rounding removed: it couldn't be applied to this shape.", 0.0, requested))
    return part


# ---------------------------------------------------------------------------
# Key turner: a flat lever with a pocket the key head slides into
# ---------------------------------------------------------------------------
def key_turner(p: dict) -> TemplateResult:
    c = p["clearance"]
    width, height, thick = p["lever_length"], p["body_height"], p["body_thickness"]
    pocket_w = p["key_head_width"] + 2 * c
    pocket_h = p["key_head_height"] + c
    pocket_t = p["key_thickness"] + 2 * c

    adjustments: list[Adjustment] = []
    corner = max(1.0, min(15.0, height / 2 - 0.5, width / 2 - 0.5))
    outline = bd.RectangleRounded(width, height, corner)
    body = bd.extrude(outline, thick)
    body = _fillet_safely(
        body, body.edges().filter_by(bd.Plane.XY), p["edge_radius"],
        cap=thick / 2 - 0.5, adjustments=adjustments)

    # Pocket opens at the bottom edge (-Y) where the blade comes out
    bottom = -height / 2
    pocket = bd.Pos(0, bottom + (pocket_h - 1) / 2, thick / 2) * bd.Box(pocket_w, pocket_h + 1, pocket_t)
    body = body - pocket

    notes: list[tuple[str, str, str, str]] = []
    if p["screw_hole"] == "m3":
        hole_y = bottom + pocket_h - KEY_SCREW_FROM_TOP
        if pocket_h > KEY_SCREW_FROM_TOP + KEY_SCREW_DIAMETER:
            body = body - bd.Pos(0, hole_y, thick / 2) * bd.Cylinder(KEY_SCREW_DIAMETER / 2, thick + 2)
            notes.append(("screw_hole", "Screw hole", "passed",
                          f"M3 screw hole {KEY_SCREW_FROM_TOP:g} mm below the top of the key head. "
                          "Check it lines up with your key's ring hole."))
        else:
            notes.append(("screw_hole", "Screw hole", "needs_attention",
                          "The key head is too short for a screw hole, so none was added. "
                          "Use glue or a tight fit instead."))

    walls = {
        "above the key": height - pocket_h,
        "beside the key": (width - pocket_w) / 2,
        "over the key face": (thick - pocket_t) / 2,
    }
    return TemplateResult(body, walls, adjustments, notes)


# ---------------------------------------------------------------------------
# Utensil handle: a round or oval grip with a rectangular hole through it
# ---------------------------------------------------------------------------
def _ellipse_wall(a: float, b: float, half_w: float, half_t: float) -> float:
    """Approximate thinnest wall between a centred rectangle and an ellipse around it."""
    along_major = a - half_w
    along_minor = b - half_t
    theta = math.atan2(half_t, half_w)
    r_ellipse = a * b / math.hypot(b * math.cos(theta), a * math.sin(theta))
    corner = r_ellipse - math.hypot(half_w, half_t)
    return min(along_major, along_minor, corner)


def utensil_handle(p: dict) -> TemplateResult:
    c = p["clearance"]
    a = p["grip_diameter"] / 2
    b = a * OVAL_RATIO if p["grip_shape"] == "oval" else a
    length = p["grip_length"]
    bore_w = p["utensil_width"] + 2 * c
    bore_t = p["utensil_thickness"] + 2 * c

    adjustments: list[Adjustment] = []
    if p["grip_shape"] == "oval":
        outer = bd.extrude(bd.Ellipse(a, b), length)
    else:
        outer = bd.Cylinder(a, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    wall = _ellipse_wall(a, b, bore_w / 2, bore_t / 2)
    outer = _fillet_safely(outer, outer.edges(), p["edge_radius"],
                           cap=max(0.0, min(wall * 0.8, length / 4)), adjustments=adjustments)
    bore = bd.Pos(0, 0, length / 2) * bd.Box(bore_w, bore_t, length + 2)
    return TemplateResult(outer - bore, {"around the utensil": wall}, adjustments)


# ---------------------------------------------------------------------------
# Pen grip: a round or three-sided grip with a round hole through it
# ---------------------------------------------------------------------------
def pen_grip(p: dict) -> TemplateResult:
    c = p["clearance"]
    size, length = p["grip_diameter"], p["grip_length"]
    bore_r = p["pen_diameter"] / 2 + c

    adjustments: list[Adjustment] = []
    if p["grip_shape"] == "triangle":
        # Grip size is the across-the-flats thickness; corners are well rounded
        tri = bd.RegularPolygon(radius=size, side_count=3)
        tri = bd.fillet(tri.vertices(), size * 0.3)
        outer = bd.extrude(tri, length)
    else:
        outer = bd.Cylinder(size / 2, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    wall = size / 2 - bore_r
    outer = _fillet_safely(outer, outer.edges().filter_by(bd.Plane.XY), p["edge_radius"],
                           cap=max(0.0, min(wall * 0.8, length / 4)), adjustments=adjustments)
    bore = bd.Pos(0, 0, length / 2) * bd.Cylinder(bore_r, length + 2)
    return TemplateResult(outer - bore, {"around the pen": wall}, adjustments)


# ---------------------------------------------------------------------------
# Jar and bottle opener: a tapered, ridged cap on a lever handle.
# Printed cap-down, so the lid opening faces up on the build plate.
# ---------------------------------------------------------------------------
def jar_opener(p: dict) -> TemplateResult:
    lid, fit = p["lid_diameter"], p["fit_range"]
    depth, wall = p["ring_height"], p["ring_wall"]
    r_open = (lid + fit) / 2          # mouth: takes lids up to lid + fit
    r_deep = (lid - fit) / 2          # against the cap plate: grips lids down to lid - fit
    r_outer = r_open + wall
    total_h = JAR_TOP_PLATE + depth
    h_len, h_w, h_t = p["handle_length"], p["handle_width"], p["handle_thickness"]

    ring = bd.Cylinder(r_outer, total_h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))

    # Handle with a rounded end, overlapping into the ring
    start_x = r_outer - wall
    end_x = r_outer + h_len - h_w / 2
    handle_2d = bd.Pos((start_x + end_x) / 2, 0) * bd.SlotCenterToCenter(end_x - start_x, h_w)
    handle = bd.extrude(handle_2d, h_t)

    # Thumb rest: a scoop in the handle's side. In use the opener is flipped,
    # so the right-hand thumb side is +Y here and the left-hand side is -Y.
    side = 1 if p["hand"] == "right" else -1
    scoop_x = r_outer + min(h_len * 0.35, h_len - h_w)
    scoop_y = side * (h_w / 2 + JAR_THUMB_RADIUS - JAR_THUMB_DEPTH)
    handle = handle - bd.Pos(scoop_x, scoop_y, h_t / 2) * bd.Cylinder(JAR_THUMB_RADIUS, h_t + 2)

    body = ring + handle

    # Ridged, tapered cavity: a star profile at the mouth, narrowing toward the plate
    teeth = max(12, min(40, round(math.pi * lid / JAR_TOOTH_PITCH)))
    points = []
    for i in range(teeth * 2):
        angle = math.pi * i / teeth
        r = r_open if i % 2 == 0 else r_open - JAR_TOOTH_DEPTH
        points.append((r * math.cos(angle), r * math.sin(angle)))
    star = bd.Polygon(*points, align=None)
    taper = math.degrees(math.atan((r_open - r_deep) / depth))
    cavity = bd.extrude(bd.Pos(0, 0, total_h + 0.01) * star, depth + 0.01, dir=(0, 0, -1), taper=taper)
    body = body - cavity

    notes: list[tuple[str, str, str, str]] = []
    if h_t > total_h:
        notes.append(("handle_clearance", "Handle clearance", "needs_attention",
                      f"The handle ({h_t:g} mm) is deeper than the cap ({total_h:g} mm), so it may touch "
                      "the jar's shoulder. Make the handle thinner or the grip depth bigger."))
    else:
        notes.append(("handle_clearance", "Handle clearance", "passed",
                      "The handle sits above the lid's edge, clear of the jar."))
    notes.append(("lid_range", "Lid range", "passed",
                  f"Grips lids from {lid - fit:g} to {lid + fit:g} mm across."))

    walls = {
        "ring wall": wall,
        "cap plate": JAR_TOP_PLATE,
        "handle beside the thumb rest": h_w - JAR_THUMB_DEPTH,
    }
    return TemplateResult(body, walls, [], notes)


# ---------------------------------------------------------------------------
# Universal adaptive grip: a thick handle with a socket for a thin tool
# ---------------------------------------------------------------------------
def _contoured_handle(radius: float, length: float) -> bd.Part:
    """A handle that narrows gently in the middle so fingers settle into place."""
    profile = [
        (radius * 0.94, 0.0),
        (radius * 1.00, length * 0.18),
        (radius * 0.86, length * 0.55),
        (radius * 1.00, length * 0.86),
        (radius * 0.95, length),
    ]
    curve = bd.Spline(*[(x, 0, z) for x, z in profile])
    edges = [
        bd.Line((0, 0, 0), (profile[0][0], 0, 0)),
        curve,
        bd.Line((profile[-1][0], 0, length), (0, 0, length)),
        bd.Line((0, 0, length), (0, 0, 0)),
    ]
    face = bd.make_face(edges)
    return bd.revolve(face, bd.Axis.Z)


def universal_grip(p: dict) -> TemplateResult:
    c = p["clearance"]
    radius, length = p["handle_diameter"] / 2, p["grip_length"]
    shape, orient = p["ergonomic_shape"], p["orientation"]
    bore_r = p["tool_diameter"] / 2 + c

    adjustments: list[Adjustment] = []
    if shape == "oval":
        handle = bd.extrude(bd.Ellipse(radius, radius * OVAL_RATIO), length)
        thinnest_radius = radius * OVAL_RATIO
    elif shape == "contoured":
        handle = _contoured_handle(radius, length)
        thinnest_radius = radius * 0.86
    else:
        handle = bd.Cylinder(radius, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        thinnest_radius = radius

    notes: list[tuple[str, str, str, str]] = []
    if orient == "straight":
        body = handle - bd.Pos(0, 0, length / 2) * bd.Cylinder(bore_r, length + 2)
        walls = {"around the tool": thinnest_radius - bore_r}
    elif orient == "angled":
        depth = p["socket_depth"]
        boss_r = bore_r + GRIP_BOSS_WALL
        tilt = bd.Rot(0, 45, 0)
        # Boss starts inside the top of the handle and leans out at 45 degrees
        base = bd.Pos(0, 0, length - boss_r * 0.7)
        boss = base * tilt * bd.Cylinder(boss_r, depth + boss_r * 1.6,
                                         align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        # The socket starts inside the boss (clear of the handle top) and opens at the boss tip
        socket = base * tilt * bd.Pos(0, 0, boss_r * 1.6) * bd.Cylinder(
            bore_r, depth + 1, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        body = handle + boss - socket
        walls = {"around the tool": GRIP_BOSS_WALL}
        notes.append(("socket", "Socket", "passed",
                      f"{depth:g} mm deep socket, angled 45° from the handle."))
    else:  # perpendicular: a hole straight across, near the top
        z = length - (bore_r + GRIP_END_WALL)
        hole = bd.Pos(0, 0, z) * bd.Rot(0, 90, 0) * bd.Cylinder(bore_r, radius * 2 + 4)
        body = handle - hole
        walls = {"beside the tool": thinnest_radius - bore_r, "above the tool": GRIP_END_WALL}
        notes.append(("socket", "Socket", "passed",
                      "The tool passes straight across the top of the handle."))

    # Soften the bottom end (fixed 2 mm; not a user setting, so it is skipped quietly if it can't fit)
    if shape != "contoured":
        try:
            rounded = bd.fillet(body.edges().filter_by(bd.Plane.XY).group_by(bd.Axis.Z)[0], 2.0)
            if rounded.is_valid:
                body = rounded
        except Exception:
            pass
    return TemplateResult(body, walls, adjustments, notes)


TEMPLATES = {
    "key_turner": key_turner,
    "utensil_handle": utensil_handle,
    "pen_grip": pen_grip,
    "jar_opener": jar_opener,
    "universal_grip": universal_grip,
}
