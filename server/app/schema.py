"""Scene graph schema: the strict contract between the vision LLM and the sim.

All coordinates are normalized to the source image: x, y, w, h, r are in
[0, 1] relative to image width/height. Angles are degrees, clockwise
(matter.js convention). The frontend scales everything to the displayed
image size so the simulation registers onto the photo's pixels.
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

BodyType = Literal["circle", "rect", "ramp"]

NORM = Field(ge=0.0, le=1.0)
SIZE = Field(gt=0.0, le=1.0)


class Body(BaseModel):
    """A single rigid body recognized in the sketch."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(default="", max_length=64)
    type: BodyType
    x: float = NORM
    y: float = NORM
    w: float | None = Field(default=None, gt=0.0, le=1.0)
    h: float | None = Field(default=None, gt=0.0, le=1.0)
    r: float | None = Field(default=None, gt=0.0, le=0.5)
    angle: float = Field(default=0.0, ge=-180.0, le=180.0)
    static: bool = False

    @model_validator(mode="after")
    def check_dimensions(self) -> "Body":
        if self.type == "circle":
            if self.r is None:
                raise ValueError("circle bodies require r")
        elif self.w is None or self.h is None:
            raise ValueError(f"{self.type} bodies require w and h")
        return self


class PinConstraint(BaseModel):
    """Pins a body to a fixed world point (e.g. a pendulum pivot)."""

    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=64)
    point: dict[str, float]
    stiffness: float = Field(default=1.0, gt=0.0, le=1.0)

    @model_validator(mode="after")
    def check_point(self) -> "PinConstraint":
        keys = set(self.point.keys())
        if keys != {"x", "y"}:
            raise ValueError("point must have exactly x and y keys")
        for axis, value in self.point.items():
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"point.{axis} must be within [0, 1]")
        return self


class SceneGraph(BaseModel):
    """Top-level scene: what the LLM must emit, what the sim consumes."""

    model_config = ConfigDict(extra="forbid")

    bodies: list[Body] = Field(min_length=1, max_length=32)
    constraints: list[PinConstraint] = Field(default_factory=list, max_length=8)
    gravity: float = Field(default=1.0, ge=0.0, le=3.0)
    hints: list[str] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def check_constraint_targets(self) -> "SceneGraph":
        ids = {body.id for body in self.bodies if body.id}
        for constraint in self.constraints:
            if constraint.body not in ids:
                raise ValueError(
                    f"constraint targets unknown body id {constraint.body!r}"
                )
        return self


class SceneParseError(Exception):
    """Raised when model output cannot be turned into a valid SceneGraph."""

    def __init__(self, message: str, raw_text: str) -> None:
        super().__init__(message)
        self.raw_text = raw_text


def extract_json_block(text: str) -> str:
    """Pull the first JSON object out of model output (tolerates fences)."""
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise SceneParseError("no JSON object found in model output", text)
    return text[start : end + 1]


def parse_scene(text: str) -> SceneGraph:
    """Parse raw model text into a validated SceneGraph or raise SceneParseError."""
    block = extract_json_block(text)
    try:
        payload = json.loads(block)
    except json.JSONDecodeError as exc:
        raise SceneParseError(f"invalid JSON: {exc}", text) from exc
    try:
        return SceneGraph.model_validate(payload)
    except ValidationError as exc:
        raise SceneParseError(f"schema validation failed: {exc}", text) from exc
