# PAPERLIVE

**Photograph a hand-drawn physics diagram and watch your own ink come alive.**

Sketch a ramp and a ball on paper. Snap a photo (or drop the file in). A vision
LLM reads the drawing, converts it into a strict JSON scene graph, and a live
[matter.js](https://brm.io/matter-js/) simulation runs *directly on top of your
photo* — your pencil strokes become rigid bodies with gravity, friction, and a
floating velocity readout.

## The 30-second demo

1. `make dev` (or the two commands under Quick start) — no API key needed.
2. Open http://localhost:5173 and click the **"Ramp & Ball"** sample
   (or drop in your own sketch if `ANTHROPIC_API_KEY` is set).
3. ~3 seconds later the scene graph lands, bodies snap onto the drawing,
   and the ball rolls down the ramp — with a live `v = … m/s` readout
   chasing the fastest body.
4. Hit **Reset**, hit **Play**, do it again. That's it. That's the demo.

## How it works

```
                 ┌─────────────────────────────────────────────────┐
                 │                    web/ (React + Vite)          │
                 │                                                 │
  photo/sample  ─┤  UploadZone ──► POST /api/analyze               │
                 │                        │                        │
                 │  <img sketch>          ▼          normalized    │
                 │      ▲          scene graph JSON  0–1 coords    │
                 │      │                 │                        │
                 │  ┌───┴─────────────────▼─────────────────────┐  │
                 │  │  SimCanvas: matter.js world scaled to the │  │
                 │  │  displayed image → ink-styled bodies drawn│  │
                 │  │  OVER the photo + velocity HUD            │  │
                 │  └───────────────────────────────────────────┘  │
                 └────────────────────────┬────────────────────────┘
                                          │ /api (Vite proxy → :8000)
                 ┌────────────────────────▼────────────────────────┐
                 │                server/ (FastAPI)                │
                 │                                                 │
                 │  /api/analyze ──► VisionProvider                │
                 │                    ├─ MockVision  (no API key,  │
                 │                    │   canned scene graphs for  │
                 │                    │   3 bundled sketches)      │
                 │                    └─ ClaudeVision (Anthropic,  │
                 │                        claude-sonnet-5, strict  │
                 │                        JSON schema + 1 repair   │
                 │                        round-trip on bad JSON)  │
                 │                                                 │
                 │  Pydantic SceneGraph validation ── 422 + raw    │
                 │  text if the model fails twice                  │
                 └─────────────────────────────────────────────────┘
```

The scene graph uses **normalized 0–1 coordinates**; the frontend scales them
to the displayed image size, so the simulation registers onto the photo's
pixels at any viewport size.

## Quick start

Backend (Python 3.11+):

```bash
cd server
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (Node 20+):

```bash
cd web
npm install
npm run dev        # http://localhost:5173, /api proxied to :8000
```

**Zero-API-key demo mode** is the default: with no `ANTHROPIC_API_KEY` in the
environment, the server uses `MockVision`, which returns canned scene graphs
for the three bundled sample sketches (ramp & ball, pendulum, box drop) and a
deterministic canned scene for arbitrary uploads.

**Real mode:** `export ANTHROPIC_API_KEY=sk-ant-…` and restart the server.
Uploaded photos are sent to Claude (`claude-sonnet-5`) with a strict JSON
schema prompt; invalid JSON gets exactly one repair round-trip before the API
gives up with a 422 that includes the raw model text.

## API

| Route | Description |
|---|---|
| `GET /api/samples` | List bundled sample sketches |
| `GET /api/samples/{name}/image` | SVG sketch image for a sample |
| `POST /api/analyze` | Multipart `image` **or** JSON `{"sample": "ramp_ball"}` → scene graph |

Scene graph shape:

```json
{
  "bodies": [
    {"id": "ball", "type": "circle", "x": 0.22, "y": 0.30, "r": 0.045, "static": false},
    {"id": "ramp", "type": "ramp",   "x": 0.50, "y": 0.62, "w": 0.72, "h": 0.035, "angle": 18, "static": true}
  ],
  "constraints": [],
  "gravity": 1.0,
  "hints": ["ball rolls down the ramp"]
}
```

## Tests

```bash
cd server && pytest         # schema validation, API routes, repair loop
ruff check .                # lint
cd ../web && npm run build  # production build
```

## Project status (honest edition)

Built as a hackathon flagship — sharp demo, honest edges:

- ✅ Mock demo mode, schema validation, repair loop, and the overlay sim are real and tested.
- ✅ Circle / rect / ramp bodies, pin constraints (pendulum), gravity + hints.
- ⚠️ Claude vision mode is wired and schema-guarded but quality depends on sketch clarity; messy multi-object drawings can confuse it.
- ⚠️ No springs, ropes, or motors yet; constraints are rigid pins only.
- ⚠️ Coordinate mapping assumes the photo is roughly axis-aligned — no perspective correction.
- ❌ No persistence, accounts, or mobile camera capture flow (file upload works on mobile).

## License

[MIT](LICENSE)
