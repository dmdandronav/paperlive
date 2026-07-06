"""Schema validation: valid and invalid scene graphs."""

import pytest
from pydantic import ValidationError

from app.schema import SceneGraph, SceneParseError, parse_scene

VALID_SCENE = {
    "bodies": [
        {"id": "ground", "type": "rect", "x": 0.5, "y": 0.9, "w": 0.8, "h": 0.05, "static": True},
        {"id": "ball", "type": "circle", "x": 0.3, "y": 0.2, "r": 0.05},
    ],
    "constraints": [],
    "gravity": 1.0,
    "hints": ["ball falls onto the ground"],
}


def test_valid_scene_parses():
    scene = SceneGraph.model_validate(VALID_SCENE)
    assert len(scene.bodies) == 2
    assert scene.bodies[0].static is True
    assert scene.bodies[1].r == 0.05


def test_circle_requires_radius():
    with pytest.raises(ValidationError, match="circle bodies require r"):
        SceneGraph.model_validate(
            {"bodies": [{"type": "circle", "x": 0.5, "y": 0.5}]}
        )


def test_rect_requires_width_and_height():
    with pytest.raises(ValidationError, match="require w and h"):
        SceneGraph.model_validate(
            {"bodies": [{"type": "rect", "x": 0.5, "y": 0.5, "w": 0.2}]}
        )


def test_coordinates_must_be_normalized():
    with pytest.raises(ValidationError):
        SceneGraph.model_validate(
            {"bodies": [{"type": "circle", "x": 1.5, "y": 0.5, "r": 0.05}]}
        )


def test_empty_bodies_rejected():
    with pytest.raises(ValidationError):
        SceneGraph.model_validate({"bodies": []})


def test_extra_fields_forbidden():
    bad = {**VALID_SCENE, "surprise": True}
    with pytest.raises(ValidationError):
        SceneGraph.model_validate(bad)


def test_constraint_must_target_known_body():
    scene = {
        "bodies": [{"id": "bob", "type": "circle", "x": 0.5, "y": 0.5, "r": 0.05}],
        "constraints": [{"body": "ghost", "point": {"x": 0.5, "y": 0.1}}],
    }
    with pytest.raises(ValidationError, match="unknown body id"):
        SceneGraph.model_validate(scene)


def test_constraint_point_must_have_xy_in_range():
    scene = {
        "bodies": [{"id": "bob", "type": "circle", "x": 0.5, "y": 0.5, "r": 0.05}],
        "constraints": [{"body": "bob", "point": {"x": 0.5, "y": 2.0}}],
    }
    with pytest.raises(ValidationError, match="within"):
        SceneGraph.model_validate(scene)


def test_gravity_out_of_range_rejected():
    with pytest.raises(ValidationError):
        SceneGraph.model_validate({**VALID_SCENE, "gravity": 9.8})


def test_parse_scene_tolerates_code_fences():
    import json

    text = "```json\n" + json.dumps(VALID_SCENE) + "\n```"
    scene = parse_scene(text)
    assert len(scene.bodies) == 2


def test_parse_scene_rejects_prose():
    with pytest.raises(SceneParseError):
        parse_scene("Sorry, I cannot see any physics diagram here.")


def test_parse_scene_rejects_invalid_json():
    with pytest.raises(SceneParseError, match="invalid JSON"):
        parse_scene('{"bodies": [,]}')
