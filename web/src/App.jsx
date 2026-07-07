import { useEffect, useRef, useState } from 'react';
import SimCanvas from './components/SimCanvas.jsx';

// PAPERLIVE: pick a bundled sketch or drop your own, the backend returns a
// physics scene graph, and matter.js runs it on top of the original image.

export default function App() {
  const [samples, setSamples] = useState([]);
  const [scene, setScene] = useState(null);
  const [imageUrl, setImageUrl] = useState(null);
  const [running, setRunning] = useState(false);
  const [resetKey, setResetKey] = useState(0);
  const [speed, setSpeed] = useState(0);
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const objectUrlRef = useRef(null);

  useEffect(() => {
    fetch('/api/samples')
      .then((r) => r.json())
      .then(setSamples)
      .catch(() => setStatus('Backend unreachable — start the server on :8000.'));
    return () => {
      if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
    };
  }, []);

  function loadScene(nextScene, nextImageUrl, sourceLabel) {
    setScene(nextScene);
    setImageUrl(nextImageUrl);
    setResetKey((k) => k + 1);
    setRunning(true);
    setStatus(sourceLabel);
  }

  async function pickSample(sample) {
    setBusy(true);
    setStatus(`Analyzing “${sample.title}”…`);
    try {
      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sample: sample.name }),
      });
      if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
      const { scene: sc } = await res.json();
      loadScene(sc, sample.image_url, `${sample.title} — ${sc.bodies.length} bodies`);
    } catch (e) {
      setStatus(`Could not analyze: ${e.message}`);
    } finally {
      setBusy(false);
    }
  }

  async function analyzeFile(file) {
    if (!file) return;
    setBusy(true);
    setStatus(`Reading your sketch…`);
    try {
      const form = new FormData();
      form.append('image', file);
      const res = await fetch('/api/analyze', { method: 'POST', body: form });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || res.statusText);
      }
      const { scene: sc } = await res.json();
      if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
      objectUrlRef.current = URL.createObjectURL(file);
      loadScene(sc, objectUrlRef.current, `your sketch — ${sc.bodies.length} bodies`);
    } catch (e) {
      setStatus(`Could not analyze: ${e.message}`);
    } finally {
      setBusy(false);
    }
  }

  function onDrop(e) {
    e.preventDefault();
    setDragOver(false);
    analyzeFile(e.dataTransfer.files?.[0]);
  }

  return (
    <div className="app">
      <header className="masthead">
        <h1>PAPERLIVE</h1>
        <p className="tagline">Draw physics. Watch your ink come alive.</p>
      </header>

      <div className="workbench">
        <aside className="rail">
          <h2>Sample sketches</h2>
          <div className="sample-list">
            {samples.map((s) => (
              <button
                key={s.name}
                className="sample-button"
                onClick={() => pickSample(s)}
                disabled={busy}
              >
                {s.title}
              </button>
            ))}
          </div>

          <label
            className={`drop-zone ${dragOver ? 'is-over' : ''}`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={onDrop}
          >
            <input
              type="file"
              accept="image/*"
              hidden
              onChange={(e) => analyzeFile(e.target.files?.[0])}
            />
            <span>Drop a photo of your sketch<br />or click to choose</span>
          </label>

          <p className="hints">
            Draw a ramp, a ball, a pendulum. The clearer the strokes, the better
            the read.
          </p>
        </aside>

        <main className="stage-frame">
          {scene ? (
            <SimCanvas
              scene={scene}
              imageUrl={imageUrl}
              running={running}
              resetKey={resetKey}
              onSpeed={setSpeed}
            />
          ) : (
            <div className="stage-empty">
              <p>Pick a sample or drop a sketch to bring it to life.</p>
            </div>
          )}

          <div className="transport">
            <button
              className="play"
              onClick={() => setRunning((r) => !r)}
              disabled={!scene}
            >
              {running ? '❚❚ Pause' : '▶ Play'}
            </button>
            <button onClick={() => setResetKey((k) => k + 1)} disabled={!scene}>
              ↺ Reset
            </button>
            <span className="velocity">
              {speed > 0.05 ? `${speed.toFixed(1)} px/frame` : 'at rest'}
            </span>
          </div>

          {status && <p className="status">{status}</p>}
        </main>
      </div>
    </div>
  );
}
