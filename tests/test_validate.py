import math

import pytest

from cad.library import PRESETS
from cad.specs import get_device
from cad.validate import generate_design, normalize


def _defaults(device_id):
    return get_device(device_id).defaults()


def _by_id(result, check_id):
    return next(c for c in result.checks if c.id == check_id)


def test_defaults_pass_and_produce_stl():
    result = generate_design("pen_grip", _defaults("pen_grip"))
    assert result.ok and result.stl and result.filename == "printable-pen-grip.stl"
    assert all(c.status == "passed" for c in result.checks)


def test_unknown_device_raises():
    with pytest.raises(KeyError):
        generate_design("toaster", {})


def test_missing_fit_critical_value_fails_without_stl():
    params = _defaults("key_turner")
    del params["key_head_width"]
    result = generate_design("key_turner", params)
    assert not result.ok and result.stl is None
    assert _by_id(result, "param:key_head_width").status == "failed"


def test_missing_comfort_value_uses_default():
    params = _defaults("key_turner")
    del params["lever_length"]
    result = generate_design("key_turner", params)
    assert result.ok and result.params["lever_length"] == 90


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf, "28", True, None, [28]])
def test_non_numbers_and_non_finite_fail(bad):
    params = {**_defaults("key_turner"), "key_head_width": bad}
    result = generate_design("key_turner", params)
    assert not result.ok
    assert _by_id(result, "param:key_head_width").status == "failed"


def test_out_of_range_fit_critical_fails_with_spec_message():
    result = generate_design("key_turner", {**_defaults("key_turner"), "key_head_width": 60})
    check = _by_id(result, "param:key_head_width")
    assert check.status == "failed"
    assert check.message == "Key head width must be between 15 and 40 mm. Measure the widest part of the key."
    assert not result.ok and result.stl is None


def test_out_of_range_comfort_value_is_adjusted_and_reported():
    result = generate_design("key_turner", {**_defaults("key_turner"), "lever_length": 500})
    check = _by_id(result, "param:lever_length")
    assert check.status == "adjusted" and "180" in check.message
    assert result.params["lever_length"] == 180
    assert result.ok


def test_inches_are_converted_at_the_boundary():
    device = get_device("pen_grip")
    in_inches = {k: (v / 25.4 if isinstance(v, (int, float)) else v) for k, v in device.defaults().items()}
    in_inches["pen_diameter"] = 0.5
    params, checks = normalize(device, in_inches, units="in")
    assert not checks
    assert params["pen_diameter"] == pytest.approx(12.7)
    assert params["grip_length"] == pytest.approx(45)


def test_wrong_units_fail():
    result = generate_design("pen_grip", _defaults("pen_grip"), units="furlongs")
    assert not result.ok and _by_id(result, "units").status == "failed"


def test_invalid_choice_fails():
    result = generate_design("pen_grip", {**_defaults("pen_grip"), "grip_shape": "star"})
    assert not result.ok and _by_id(result, "param:grip_shape").status == "failed"


def test_thin_wall_fails_and_blocks_download():
    # A 16 mm pen in an 18 mm grip leaves 0.7 mm of wall
    params = {**_defaults("pen_grip"), "pen_diameter": 16, "grip_diameter": 18, "clearance": 0.3}
    result = generate_design("pen_grip", params)
    walls = _by_id(result, "walls")
    assert walls.status == "failed" and walls.value < 1.2
    assert not result.ok and result.stl is None


def test_borderline_wall_needs_attention_but_downloads():
    params = {**_defaults("key_turner"), "body_thickness": 8, "key_thickness": 4}
    result = generate_design("key_turner", params)
    assert _by_id(result, "walls").status == "needs_attention"
    assert result.ok and result.stl


def test_tight_clearance_needs_attention():
    result = generate_design("pen_grip", {**_defaults("pen_grip"), "clearance": 0.1})
    assert _by_id(result, "clearance").status == "needs_attention"


def test_oversize_design_fails_build_plate():
    params = {**_defaults("jar_opener"), "lid_diameter": 100, "fit_range": 6, "handle_length": 180}
    result = generate_design("jar_opener", params)
    plate = _by_id(result, "build_plate")
    assert plate.status == "failed" and plate.value > 200
    assert not result.ok and result.stl is None


def test_handle_deeper_than_cap_needs_attention():
    params = {**_defaults("jar_opener"), "handle_thickness": 30}
    assert _by_id(generate_design("jar_opener", params), "handle_clearance").status == "needs_attention"


@pytest.mark.parametrize("preset", PRESETS, ids=[p.id for p in PRESETS])
def test_every_preset_runs_through_the_same_pipeline(preset):
    result = generate_design(preset.device, preset.full_params())
    assert result.ok and result.stl, [c.message for c in result.checks if c.status == "failed"]
    assert preset.verified is False  # nothing has been fit-tested yet
