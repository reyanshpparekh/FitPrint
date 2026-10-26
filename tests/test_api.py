import base64

from fastapi.testclient import TestClient

from cad.specs import get_device
from server.main import app

client = TestClient(app)


def test_devices_lists_specs_for_the_form():
    data = client.get("/api/devices").json()
    assert data["build_plate_mm"] == 200
    assert len(data["devices"]) == 5
    first = data["devices"][0]["params"][0]
    assert {"id", "label", "help", "guide", "min", "max", "default", "unit"} <= first.keys()


def test_library_lists_unverified_presets():
    presets = client.get("/api/library").json()["presets"]
    assert len(presets) == 10
    assert all(p["verified"] is False and p["params"] for p in presets)


def test_generate_returns_stl_and_checks():
    params = get_device("utensil_handle").defaults()
    data = client.post("/api/generate", json={"device": "utensil_handle", "params": params}).json()
    assert data["ok"] is True
    stl = base64.b64decode(data["stl_base64"])
    assert len(stl) > 84
    assert data["size_mm"] == [35.0, 35.0, 100.0]
    assert {c["status"] for c in data["checks"]} == {"passed"}


def test_generate_failure_has_checks_but_no_stl():
    data = client.post("/api/generate", json={"device": "key_turner", "params": {"key_head_width": 99}}).json()
    assert data["ok"] is False and data["stl_base64"] is None
    assert any(c["status"] == "failed" for c in data["checks"])


def test_generate_unknown_device_is_404():
    assert client.post("/api/generate", json={"device": "toaster"}).status_code == 404


def test_generate_malformed_body_is_422():
    assert client.post("/api/generate", json={"params": {}}).status_code == 422
    assert client.post("/api/generate", content=b"not json", headers={"content-type": "application/json"}).status_code == 422


def test_generate_accepts_inches():
    params = {**get_device("pen_grip").defaults(), "pen_diameter": 0.35, "grip_diameter": 0.9,
              "grip_length": 1.8, "clearance": 0.012, "edge_radius": 0.08}
    data = client.post("/api/generate", json={"device": "pen_grip", "params": params, "units": "in"}).json()
    assert data["ok"] is True and data["params"]["pen_diameter"] == 8.89


def test_suggest_uses_rules_only():
    data = client.post("/api/suggest", json={"device": "pen_grip", "profile": {"grip": "reduced"}}).json()
    assert data["params"] == {"grip_diameter": 25}
    assert client.post("/api/suggest", json={"device": "toaster", "profile": {}}).status_code == 404


def test_interpret_is_not_configured_yet():
    response = client.post("/api/interpret", json={"description": "turning keys hurts"})
    assert response.status_code == 503 and "isn't connected" in response.json()["detail"]


def test_static_site_is_served_without_shadowing_api():
    assert client.get("/").status_code == 200
    assert "PrintAble" in client.get("/design.html").text
    assert client.get("/api/devices").headers["content-type"].startswith("application/json")
