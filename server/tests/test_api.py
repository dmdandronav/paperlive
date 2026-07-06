"""API endpoints via TestClient (keyless demo mode)."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schema import SceneGraph


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return TestClient(app)


def test_health_reports_mock_mode(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "mode": "mock"}


def test_samples_lists_bundled_sketches(client):
    response = client.get("/api/samples")
    assert response.status_code == 200
    names = {entry["name"] for entry in response.json()}
    assert {"box_drop", "pendulum", "ramp_ball"} <= names
    for entry in response.json():
        assert entry["image_url"].startswith("/api/samples/")


def test_sample_image_served_as_svg(client):
    response = client.get("/api/samples/pendulum/image")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")


def test_sample_image_unknown_404(client):
    assert client.get("/api/samples/nope/image").status_code == 404


def test_analyze_sample_json_mode(client):
    response = client.post("/api/analyze", json={"sample": "ramp_ball"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "sample"
    SceneGraph.model_validate(payload["scene"])  # round-trips through the schema


def test_analyze_sample_form_mode(client):
    response = client.post(
        "/api/analyze", files={"sample": (None, "box_drop")}
    )  # multipart with a text field
    assert response.status_code == 200
    assert response.json()["source"] == "sample"


def test_analyze_unknown_sample_404(client):
    assert client.post("/api/analyze", json={"sample": "nope"}).status_code == 404


def test_analyze_missing_sample_400(client):
    assert client.post("/api/analyze", json={}).status_code == 400


def test_analyze_upload_uses_mock_provider(client):
    response = client.post(
        "/api/analyze",
        files={"image": ("sketch.png", b"fake png bytes", "image/png")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "vision"
    scene = SceneGraph.model_validate(payload["scene"])
    assert any("demo mode" in hint for hint in scene.hints)


def test_analyze_upload_rejects_bad_media_type(client):
    response = client.post(
        "/api/analyze",
        files={"image": ("sketch.tiff", b"bytes", "image/tiff")},
    )
    assert response.status_code == 415


def test_analyze_upload_rejects_empty_file(client):
    response = client.post(
        "/api/analyze",
        files={"image": ("empty.png", b"", "image/png")},
    )
    assert response.status_code == 400


def test_analyze_wrong_content_type_415(client):
    response = client.post(
        "/api/analyze", content="hello", headers={"content-type": "text/plain"}
    )
    assert response.status_code == 415


def test_analyze_invalid_json_400(client):
    response = client.post(
        "/api/analyze", content="{not json", headers={"content-type": "application/json"}
    )
    assert response.status_code == 400
