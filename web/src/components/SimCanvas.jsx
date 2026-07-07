// Renders the source sketch with matter.js bodies simulated on top of it.
import Matter from 'matter-js';
import { useEffect, useRef, useState } from 'react';
import { buildWorld, destroyWorld, maxSpeed } from '../lib/physics.js';

const SPEED_REPORT_MS = 120;

export default function SimCanvas({ scene, imageUrl, running, resetKey, onSpeed }) {
  const frameRef = useRef(null);
  const canvasRef = useRef(null);
  const runningRef = useRef(running);
  const [size, setSize] = useState(null);

  runningRef.current = running;

  // Track the displayed image size (normalized coords scale to this).
  useEffect(() => {
    const frame = frameRef.current;
    if (!frame) return undefined;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      if (width > 0 && height > 0) setSize({ width, height });
    });
    observer.observe(frame);
    return () => observer.disconnect();
  }, [imageUrl]);

  // (Re)build the world whenever scene, size, or resetKey changes; run the loop.
  useEffect(() => {
    if (!scene || !size) return undefined;
    const canvas = canvasRef.current;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = size.width * dpr;
    canvas.height = size.height * dpr;
    const ctx = canvas.getContext('2d');
    ctx.scale(dpr, dpr);

    const { engine, dynamicBodies } = buildWorld(scene, size.width, size.height);
    let rafId;
    let lastTime;
    let lastReport = 0;

    const tick = (time) => {
      if (runningRef.current) {
        const delta = lastTime === undefined ? 16.666 : Math.min(time - lastTime, 33);
        Matter.Engine.update(engine, delta);
        if (time - lastReport > SPEED_REPORT_MS) {
          lastReport = time;
          onSpeed(maxSpeed(dynamicBodies));
        }
      }
      lastTime = time;
      draw(ctx, engine, size);
      rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(rafId);
      destroyWorld(engine);
    };
  }, [scene, size, resetKey, onSpeed]);

  return (
    <figure className="stage-frame" ref={frameRef} style={{ margin: 0 }}>
      <img src={imageUrl} alt="Hand-drawn physics sketch" draggable={false} />
      <canvas ref={canvasRef} aria-hidden="true" />
    </figure>
  );
}

function draw(ctx, engine, size) {
  ctx.clearRect(0, 0, size.width, size.height);
  const ink = cssVar('--color-ink', '#2b2d3a');
  const accent = cssVar('--color-accent', '#d84a2a');

  for (const body of Matter.Composite.allBodies(engine.world)) {
    const kind = body.plugin?.paperlive?.type;
    if (kind === 'bounds') continue;
    ctx.beginPath();
    const [first, ...rest] = body.vertices;
    if (body.circleRadius) {
      ctx.arc(body.position.x, body.position.y, body.circleRadius, 0, Math.PI * 2);
    } else {
      ctx.moveTo(first.x, first.y);
      for (const vertex of rest) ctx.lineTo(vertex.x, vertex.y);
      ctx.closePath();
    }
    ctx.fillStyle = body.isStatic ? 'rgba(43,45,58,0.08)' : hexToAlpha(accent, 0.22);
    ctx.strokeStyle = body.isStatic ? ink : accent;
    ctx.lineWidth = 2;
    ctx.fill();
    ctx.stroke();
    if (body.circleRadius && !body.isStatic) spinMark(ctx, body, accent);
  }

  ctx.strokeStyle = ink;
  ctx.setLineDash([5, 4]);
  for (const constraint of Matter.Composite.allConstraints(engine.world)) {
    const a = constraint.pointA;
    const b = constraint.bodyB
      ? Matter.Vector.add(constraint.bodyB.position, constraint.pointB)
      : constraint.pointB;
    ctx.beginPath();
    ctx.moveTo(a.x, a.y);
    ctx.lineTo(b.x, b.y);
    ctx.stroke();
  }
  ctx.setLineDash([]);
}

/** Radius line so rotation is visible on circles. */
function spinMark(ctx, body, color) {
  ctx.beginPath();
  ctx.moveTo(body.position.x, body.position.y);
  ctx.lineTo(
    body.position.x + Math.cos(body.angle) * body.circleRadius,
    body.position.y + Math.sin(body.angle) * body.circleRadius,
  );
  ctx.strokeStyle = color;
  ctx.stroke();
}

function cssVar(name, fallback) {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

function hexToAlpha(color, alpha) {
  // Works for any CSS color via canvas-independent trick: rely on globalAlpha instead.
  return color.startsWith('oklch') ? color.replace(')', ` / ${alpha})`) : color;
}
