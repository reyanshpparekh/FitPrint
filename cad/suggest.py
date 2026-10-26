"""Rule-based size suggestions from the user's saved profile (no AI).

Only comfort settings are suggested (grip size, lever length, rounding,
handedness). Fit-critical measurements of the user's object are never touched.
Every suggestion carries a plain-language reason. The profile is used for this
one calculation and is not stored or logged.
"""

from __future__ import annotations

import math

from cad.specs import BUILD_PLATE_MM, get_device

GRIP_LEVELS = {"strong": 0, "not_sure": 0, "reduced": 1, "very_limited": 2}
HAND_CHALLENGES = {"pain", "stiff_joints", "limited_bending"}
KNOWN_CHALLENGES = HAND_CHALLENGES | {"tremor", "reduced_feeling", "one_hand"}

# Values per need level (1 = reduced grip or sore/stiff hands, 2 = very limited grip)
THICK_HANDLE = {1: 38, 2: 42}      # RA spoon study: most chose 38.1 mm; thicker needed less finger bending
PEN_GRIP = {1: 25, 2: 30}
KEY_LEVER = {1: 110, 2: 130}
JAR_HANDLE = {1: 140, 2: 170}

THICK_REASON = {
    1: "Your profile mentions a weaker or sore grip. In a study of people with rheumatoid arthritis, "
       "most chose a 38 mm handle, and thicker handles needed less finger bending.",
    2: "Your profile says your grip is very limited. Thicker handles needed less finger bending in a "
       "study of people with rheumatoid arthritis; 42 mm goes a little beyond the sizes it tested.",
}


def _need_level(profile: dict) -> int:
    level = GRIP_LEVELS.get(profile.get("grip"), 0)
    challenges = _challenges(profile)
    if challenges & HAND_CHALLENGES:
        level = max(level, 1)
    return min(level, 2)


def _challenges(profile: dict) -> set[str]:
    raw = profile.get("challenges")
    if not isinstance(raw, list):
        return set()
    return {c for c in raw if isinstance(c, str) and c in KNOWN_CHALLENGES}


def suggest(device_id: str, profile: dict | None, current: dict | None = None) -> dict:
    """Return {"params": {...changed values...}, "reasons": [...]} for one device."""
    device = get_device(device_id)
    profile = profile if isinstance(profile, dict) else {}
    values = device.defaults()
    if isinstance(current, dict):
        values.update({k: v for k, v in current.items() if k in values})

    level = _need_level(profile)
    challenges = _challenges(profile)
    changes: dict[str, tuple[float | str, str]] = {}

    def propose(param_id: str, value, reason: str) -> None:
        p = device.param(param_id)
        if p.fit_critical:
            return
        if p.kind == "length":
            # Stay in range and on the slider's step (rounding down keeps it in range)
            value = min(max(value, p.minimum), p.maximum)
            value = round(p.minimum + math.floor((value - p.minimum) / p.step + 1e-9) * p.step, 4)
            if isinstance(values[param_id], (int, float)) and values[param_id] >= value:
                return  # already at least this big
        elif values[param_id] == value:
            return
        changes[param_id] = (value, reason)

    if device.id in ("utensil_handle", "universal_grip") and level:
        pid = "grip_diameter" if device.id == "utensil_handle" else "handle_diameter"
        propose(pid, THICK_HANDLE[level], THICK_REASON[level])
    if device.id == "pen_grip" and level:
        propose("grip_diameter", PEN_GRIP[level],
                "Your profile mentions a weaker or sore grip. A thicker pen grip needs less pinching.")
    if device.id == "key_turner" and level:
        propose("lever_length", KEY_LEVER[level],
                "Your profile mentions a weaker or sore grip. A wider lever gives more leverage, "
                "so the key needs less force to turn.")
        propose("body_thickness", 16, "A slightly thicker handle is easier to hold onto.")
    if device.id == "jar_opener":
        if level:
            r_outer = (values["lid_diameter"] + values["fit_range"]) / 2 + values["ring_wall"]
            longest = BUILD_PLATE_MM - 2 * r_outer
            target = min(JAR_HANDLE[level], longest)
            propose("handle_length", target,
                    "Your profile mentions a weaker or sore grip. A longer handle gives more leverage, "
                    "so the lid needs less force."
                    + (" It's capped so the opener still fits a 200 mm build plate." if target < JAR_HANDLE[level] else ""))
        hand = profile.get("hand")
        if hand in ("left", "right"):
            propose("hand", hand, f"Your profile says you mostly use your {hand} hand.")
    if "tremor" in challenges and device.id in ("utensil_handle", "universal_grip", "pen_grip"):
        p = device.param("grip_length")
        propose("grip_length", round(min(p.maximum, values["grip_length"] * 1.2)),
                "Your profile mentions a tremor. A longer grip gives your hand more to hold.")
    if "pain" in challenges and any(p.id == "edge_radius" for p in device.params):
        p = device.param("edge_radius")
        propose("edge_radius", p.maximum, "Your profile mentions pain when gripping. Rounder edges are gentler to hold.")

    reasons = []
    for pid, (value, reason) in changes.items():
        p = device.param(pid)
        reasons.append({"id": pid, "label": p.label, "from": values[pid], "to": value, "reason": reason})
    return {"params": {pid: v for pid, (v, _) in changes.items()}, "reasons": reasons}
