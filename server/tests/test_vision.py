"""Vision providers: MockVision sample coverage and ClaudeVision repair loop."""

import json

import pytest

from app.samples import get_sample, list_samples, load_scene
from app.schema import SceneGraph, SceneParseError
from app.vision import ClaudeVision, MockVision, get_provider

VALID_SCENE_TEXT = json.dumps(
    {"bodies": [{"id": "ball", "type": "circle", "x": 0.5, "y": 0.2, "r": 0.05}]}
)


def test_bundled_samples_exist():
    names = [entry["name"] for entry in list_samples()]
    assert {"box_drop", "pendulum", "ramp_ball"} <= set(names)


@pytest.mark.parametrize("entry", list_samples(), ids=lambda e: e["name"])
def test_every_bundled_sample_loads_as_valid_scene(entry):
    sample = get_sample(entry["name"])
    assert sample is not None
    scene = load_scene(sample)
    assert isinstance(scene, SceneGraph)
    assert scene.bodies


def test_mock_vision_analyze_sample_returns_scene():
    scene = MockVision().analyze_sample("pendulum")
    assert scene is not None
    assert any(body.type == "circle" for body in scene.bodies)


def test_mock_vision_analyze_sample_unknown_returns_none():
    assert MockVision().analyze_sample("nope") is None


def test_mock_vision_analyze_image_is_deterministic_and_flagged():
    provider = MockVision()
    first = provider.analyze_image(b"some sketch bytes", "image/png")
    second = provider.analyze_image(b"some sketch bytes", "image/png")
    assert first == second
    assert any("demo mode" in hint for hint in first.hints)


def test_claude_vision_parses_first_try():
    provider = ClaudeVision(complete=lambda content: VALID_SCENE_TEXT)
    scene = provider.analyze_image(b"png bytes", "image/png")
    assert scene.bodies[0].id == "ball"


def test_claude_vision_repairs_bad_first_output():
    calls = []

    def complete(content):
        calls.append(content)
        return "oops, not json" if len(calls) == 1 else VALID_SCENE_TEXT

    scene = ClaudeVision(complete=complete).analyze_image(b"png bytes", "image/png")
    assert len(calls) == 2
    assert scene.bodies[0].id == "ball"


def test_claude_vision_second_failure_propagates():
    provider = ClaudeVision(complete=lambda content: "still not json")
    with pytest.raises(SceneParseError):
        provider.analyze_image(b"png bytes", "image/png")


def test_get_provider_mock_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert isinstance(get_provider(), MockVision)


def test_get_provider_claude_with_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    assert isinstance(get_provider(), ClaudeVision)
