from cad.specs import DEVICES, get_device
from cad.suggest import suggest


def test_no_profile_suggests_nothing():
    for device in DEVICES:
        assert suggest(device.id, {}) == {"params": {}, "reasons": []}


def test_very_limited_grip_thickens_utensil_handle():
    result = suggest("utensil_handle", {"grip": "very_limited"})
    assert result["params"]["grip_diameter"] == 42
    assert "rheumatoid arthritis" in result["reasons"][0]["reason"]


def test_sore_hands_count_as_reduced_grip():
    result = suggest("universal_grip", {"grip": "strong", "challenges": ["limited_bending"]})
    assert result["params"]["handle_diameter"] == 38


def test_never_changes_fit_critical_values():
    profile = {"grip": "very_limited", "hand": "left", "challenges": ["pain", "tremor", "stiff_joints"]}
    for device in DEVICES:
        changed = suggest(device.id, profile)["params"]
        for pid in changed:
            assert not device.param(pid).fit_critical, f"{device.id}.{pid}"


def test_suggestions_stay_in_range_and_on_step():
    profile = {"grip": "very_limited", "challenges": ["pain", "tremor"]}
    for device in DEVICES:
        for pid, value in suggest(device.id, profile)["params"].items():
            p = device.param(pid)
            if p.kind == "length":
                assert p.minimum <= value <= p.maximum
                steps = (value - p.minimum) / p.step
                assert abs(steps - round(steps)) < 1e-6, f"{device.id}.{pid}={value}"


def test_jar_handle_capped_to_build_plate():
    result = suggest("jar_opener", {"grip": "very_limited"})
    device = get_device("jar_opener")
    d = device.defaults()
    r_outer = (d["lid_diameter"] + d["fit_range"]) / 2 + d["ring_wall"]
    assert result["params"]["handle_length"] + 2 * r_outer <= 200


def test_hand_sets_jar_opener_side():
    assert suggest("jar_opener", {"hand": "left"})["params"] == {"hand": "left"}
    assert suggest("jar_opener", {"hand": "right"})["params"] == {}  # already the default


def test_ignores_junk_profile_values():
    profile = {"grip": "<script>", "challenges": "pain", "hand": 7}
    assert suggest("key_turner", profile)["params"] == {}


def test_does_not_shrink_values_already_bigger():
    result = suggest("utensil_handle", {"grip": "reduced"}, current={"grip_diameter": 45})
    assert "grip_diameter" not in result["params"]
