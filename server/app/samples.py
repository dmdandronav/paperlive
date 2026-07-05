"""Bundled sample sketches: hand-drawn-style SVGs plus canned scene graphs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .schema import SceneGraph

SAMPLES_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "samples"


@dataclass(frozen=True)
class Sample:
    name: str
    title: str
    scene_path: Path
    image_path: Path


def _discover() -> dict[str, Sample]:
    samples: dict[str, Sample] = {}
    if not SAMPLES_DIR.is_dir():
        return samples
    for scene_path in sorted(SAMPLES_DIR.glob("*.json")):
        name = scene_path.stem
        image_path = scene_path.with_suffix(".svg")
        if not image_path.is_file():
            continue
        title = json.loads(scene_path.read_text()).get("title", name)
        samples[name] = Sample(
            name=name, title=title, scene_path=scene_path, image_path=image_path
        )
    return samples


def list_samples() -> list[dict[str, str]]:
    return [
        {
            "name": sample.name,
            "title": sample.title,
            "image_url": f"/api/samples/{sample.name}/image",
        }
        for sample in _discover().values()
    ]


def get_sample(name: str) -> Sample | None:
    return _discover().get(name)


def load_scene(sample: Sample) -> SceneGraph:
    payload = json.loads(sample.scene_path.read_text())
    payload.pop("title", None)
    return SceneGraph.model_validate(payload)
