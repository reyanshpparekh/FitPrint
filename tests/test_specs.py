import math

import pytest

from cad.specs import DEVICES, Choice, Device, Param, get_device, validate_specs


def test_shipped_specs_are_sound():
    assert validate_specs() == []


def test_five_devices_with_expected_ids():
    assert [d.id for d in DEVICES] == [
        "key_turner", "utensil_handle", "pen_grip", "jar_opener", "universal_grip"]


def test_every_param_links_to_a_guide_section():
    for device in DEVICES:
        for p in device.params:
            assert p.guide.startswith("guides.html#measure-"), f"{device.id}.{p.id}"


def test_unknown_device_raises():
    with pytest.raises(KeyError):
        get_device("toaster")


def _length(pid="a", **kw):
    base = dict(label="A", help="h", guide="g", minimum=1, maximum=10, default=5, step=1)
    base.update(kw)
    return Param(pid, base.pop("label"), base.pop("help"), base.pop("guide"), **base)


def test_detects_duplicate_param_ids():
    device = Device("d", "D", "s", (_length("x"), _length("x")))
    assert any("Duplicate parameter id" in p for p in validate_specs((device,)))


def test_detects_duplicate_device_ids():
    device = Device("d", "D", "s", (_length(),))
    assert any("Duplicate device id" in p for p in validate_specs((device, device)))


def test_detects_inverted_bounds():
    device = Device("d", "D", "s", (_length(minimum=10, maximum=1, default=5),))
    assert any("Minimum not below maximum" in p for p in validate_specs((device,)))


def test_detects_default_outside_bounds():
    device = Device("d", "D", "s", (_length(default=50),))
    assert any("Default outside bounds" in p for p in validate_specs((device,)))


def test_detects_non_finite_bounds():
    device = Device("d", "D", "s", (_length(maximum=math.inf),))
    assert any("Non-finite" in p for p in validate_specs((device,)))


def test_detects_bad_choice_default():
    choice = Param("c", "C", "h", "g", kind="choice", default="z",
                   choices=(Choice("a", "A"), Choice("b", "B")))
    device = Device("d", "D", "s", (choice,))
    assert any("Default is not one of the choices" in p for p in validate_specs((device,)))


def test_to_dict_exposes_form_fields():
    data = get_device("key_turner").to_dict()
    width = next(p for p in data["params"] if p["id"] == "key_head_width")
    assert width["unit"] == "mm" and width["min"] == 15 and width["max"] == 40
    assert width["fit_critical"] is True and width["fix_hint"]
