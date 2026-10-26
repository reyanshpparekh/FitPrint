"""Named presets. Each one runs through the same pipeline as a custom design.

The sizes are development starting points from the plan and the research notes.
None has been checked against real objects yet, so every preset is marked
unverified and the Library says so.
"""

from __future__ import annotations

from dataclasses import dataclass

from cad.specs import get_device


@dataclass(frozen=True)
class Preset:
    id: str
    device: str
    name: str
    use_case: str
    params: dict
    verified: bool = False

    def full_params(self) -> dict:
        values = get_device(self.device).defaults()
        values.update(self.params)
        return values

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "device": self.device,
            "device_name": get_device(self.device).name,
            "name": self.name,
            "use_case": self.use_case,
            "params": self.full_params(),
            "verified": self.verified,
        }


PRESETS: tuple[Preset, ...] = (
    Preset("key-turner-medium", "key_turner", "Key turner, medium lever",
           "A typical house key, with a lever that still fits a key ring.",
           {"key_head_width": 28, "key_head_height": 24, "key_thickness": 2.3, "lever_length": 80}),
    Preset("key-turner-long", "key_turner", "Key turner, long lever",
           "More leverage for stiff locks or a weaker grip.",
           {"key_head_width": 28, "key_head_height": 24, "key_thickness": 2.3, "lever_length": 100,
            "body_height": 60, "body_thickness": 16}),
    Preset("utensil-handle-medium", "utensil_handle", "Utensil handle, medium",
           "A built-up grip for a standard fork or spoon.",
           {"utensil_width": 12, "utensil_thickness": 3.5, "grip_diameter": 30}),
    Preset("utensil-handle-large", "utensil_handle", "Utensil handle, large",
           "A thicker grip for stiff or painful fingers.",
           {"utensil_width": 12, "utensil_thickness": 3.5, "grip_diameter": 38}),
    Preset("pen-grip-standard", "pen_grip", "Pen grip, standard",
           "A comfortable grip for an everyday pen or pencil.",
           {"pen_diameter": 9, "grip_diameter": 22}),
    Preset("pen-grip-large", "pen_grip", "Pen grip, large three-sided",
           "A wider, three-sided grip that guides the fingers and needs less pinching.",
           {"pen_diameter": 9, "grip_diameter": 30, "grip_shape": "triangle"}),
    Preset("jar-opener-70", "jar_opener", "Jar opener, 70 mm lids",
           "Common jam and sauce jars with lids around 67 to 73 mm.",
           {"lid_diameter": 70, "fit_range": 3}),
    Preset("bottle-opener-small", "jar_opener", "Bottle cap opener",
           "Drink bottle and medicine caps from about 28 to 38 mm.",
           {"lid_diameter": 33, "fit_range": 5, "ring_height": 12, "handle_length": 100, "handle_width": 26}),
    Preset("universal-grip-toothbrush", "universal_grip", "Universal grip, toothbrush",
           "A thick, straight grip for a toothbrush or similar handle.",
           {"tool_diameter": 12, "handle_diameter": 35, "ergonomic_shape": "contoured"}),
    Preset("universal-grip-angled", "universal_grip", "Universal grip, angled",
           "An angled socket for brushes or utensils that need a different reach.",
           {"tool_diameter": 9, "handle_diameter": 35, "orientation": "angled", "socket_depth": 40}),
)

PRESETS_BY_ID = {p.id: p for p in PRESETS}
