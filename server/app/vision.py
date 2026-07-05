"""Vision providers: MockVision (keyless demo) and ClaudeVision (real mode).

The Anthropic client is constructed lazily inside the completion function —
never at import time — so the server always boots without an API key.
"""

from __future__ import annotations

import base64
import hashlib
import os
from collections.abc import Callable
from typing import Protocol

from .samples import get_sample, list_samples, load_scene
from .schema import SceneGraph, SceneParseError, parse_scene

MODEL = "claude-sonnet-5"
MAX_TOKENS = 1500

SYSTEM_PROMPT = """\
You convert photos of hand-drawn physics diagrams into a strict JSON scene graph.

Output ONLY a JSON object, no prose, matching exactly:
{
  "bodies": [
    {"id": "<short-id>", "type": "circle"|"rect"|"ramp",
     "x": <0-1>, "y": <0-1>,
     "r": <0-0.5, circles only>,
     "w": <0-1>, "h": <0-1>,  // rect and ramp only
     "angle": <-180..180 degrees, clockwise>,
     "static": true|false}
  ],
  "constraints": [
    {"body": "<body id>", "point": {"x": <0-1>, "y": <0-1>}, "stiffness": 1.0}
  ],
  "gravity": <0-3, usually 1.0>,
  "hints": ["<short phrase about expected motion>"]
}

Rules:
- Coordinates are normalized to the image: (0,0) top-left, (1,1) bottom-right.
- x,y is each body's CENTER.
- Ground lines, ramps, walls, tables => static: true. Balls, boxes => static: false.
- A line the ball should roll down is type "ramp" with the drawn tilt as angle.
- Pendulum: circle bob + a pin constraint at the drawn pivot point.
- 1 to 32 bodies. If unsure of a stroke, leave it out.
"""

REPAIR_PROMPT = """\
Your previous output could not be parsed into the required schema.

Error:
{error}

Previous output:
{raw}

Re-emit ONLY the corrected JSON object. No prose, no code fences.
"""

# Signature: (user_content_blocks) -> raw model text
CompleteFn = Callable[[list[dict]], str]


class VisionProvider(Protocol):
    def analyze_image(self, image_bytes: bytes, media_type: str) -> SceneGraph: ...


class MockVision:
    """Keyless demo provider: canned scene graphs for the bundled sketches."""

    def analyze_sample(self, name: str) -> SceneGraph | None:
        sample = get_sample(name)
        return load_scene(sample) if sample else None

    def analyze_image(self, image_bytes: bytes, media_type: str) -> SceneGraph:
        names = [entry["name"] for entry in list_samples()]
        if not names:
            raise SceneParseError("no bundled samples available", "")
        digest = hashlib.sha256(image_bytes).digest()
        chosen = names[digest[0] % len(names)]
        sample = get_sample(chosen)
        assert sample is not None
        scene = load_scene(sample)
        hints = [*scene.hints, "demo mode: canned scene (set ANTHROPIC_API_KEY)"]
        return scene.model_copy(update={"hints": hints[:8]})


class ClaudeVision:
    """Real provider: Claude vision with one repair round-trip on invalid JSON."""

    def __init__(self, complete: CompleteFn | None = None) -> None:
        self._complete = complete or _anthropic_complete

    def analyze_image(self, image_bytes: bytes, media_type: str) -> SceneGraph:
        content = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": media_type,
                    "data": base64.standard_b64encode(image_bytes).decode("ascii"),
                },
            },
            {"type": "text", "text": "Convert this sketch to the scene graph JSON."},
        ]
        raw = self._complete(content)
        try:
            return parse_scene(raw)
        except SceneParseError as first_error:
            repair_content = [
                {
                    "type": "text",
                    "text": REPAIR_PROMPT.format(error=first_error, raw=raw),
                }
            ]
            repaired = self._complete(repair_content)
            return parse_scene(repaired)  # second failure propagates


def _anthropic_complete(content: list[dict]) -> str:
    """Lazily construct the Anthropic client — never at import time."""
    import anthropic

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": content}],
    )
    return "".join(
        block.text for block in response.content if block.type == "text"
    )


def get_provider() -> MockVision | ClaudeVision:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return ClaudeVision()
    return MockVision()
