"""Every template, and every choice option, builds a valid solid that exports to STL."""

import pytest

from cad.specs import BUILD_PLATE_MM, DEVICES
from cad.templates import TEMPLATES
from cad.validate import _stl_bytes, stl_triangle_count


def _variants():
    for device in DEVICES:
        yield device.id, device.defaults()
        for p in device.params:
            if p.kind == "choice":
                for choice in p.choices:
                    if choice.value != p.default:
                        params = device.defaults()
                        params[p.id] = choice.value
                        yield f"{device.id}[{p.id}={choice.value}]", params


VARIANTS = list(_variants())


@pytest.mark.parametrize("name,params", VARIANTS, ids=[v[0] for v in VARIANTS])
def test_variant_builds_valid_printable_solid(name, params):
    device_id = name.split("[")[0]
    result = TEMPLATES[device_id](params)
    shape = result.shape
    assert shape.is_valid
    assert shape.volume > 0
    box = shape.bounding_box()
    assert abs(box.min.Z) < 1e-3, "part should rest on the build plate"
    assert max(box.size.X, box.size.Y, box.size.Z) <= BUILD_PLATE_MM
    assert result.walls and min(result.walls.values()) > 0


@pytest.mark.parametrize("device", DEVICES, ids=[d.id for d in DEVICES])
def test_default_exports_nonempty_stl(device):
    data = _stl_bytes(TEMPLATES[device.id](device.defaults()).shape)
    assert stl_triangle_count(data) > 100


def test_key_pocket_follows_key_size():
    params = dict(next(d for d in DEVICES if d.id == "key_turner").defaults())
    small = TEMPLATES["key_turner"](params).shape.volume
    params["key_head_width"] = 38
    big_pocket = TEMPLATES["key_turner"](params).shape.volume
    assert big_pocket < small


def test_thumb_rest_side_mirrors_with_hand():
    device = next(d for d in DEVICES if d.id == "jar_opener")
    right = TEMPLATES["jar_opener"]({**device.defaults(), "hand": "right"}).shape
    left = TEMPLATES["jar_opener"]({**device.defaults(), "hand": "left"}).shape
    assert abs(right.volume - left.volume) < 1e-3
    assert right.center().Y < left.center().Y  # material removed from opposite sides


def test_fillet_too_big_is_reported_as_adjustment():
    device = next(d for d in DEVICES if d.id == "key_turner")
    params = {**device.defaults(), "body_thickness": 8, "edge_radius": 6}
    result = TEMPLATES["key_turner"](params)
    assert any(a.id == "edge_radius" for a in result.adjustments)
