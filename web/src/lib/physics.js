// Build a matter.js world from a normalized scene graph (0-1 coords -> pixels).
import Matter from 'matter-js';

const WALL_THICKNESS = 200;
const RAMP_MIN_HEIGHT = 0.012; // thin drawn lines still need a solid slab

/**
 * Create an engine whose bodies mirror the scene graph, scaled to width x height px.
 * Returns { engine, dynamicBodies } — caller owns stepping and cleanup.
 */
export function buildWorld(scene, width, height) {
  const engine = Matter.Engine.create();
  engine.gravity.y = scene.gravity ?? 1;

  const bodies = scene.bodies.map((body) => toMatterBody(body, width, height));
  const constraints = (scene.constraints ?? []).map((constraint) =>
    toMatterConstraint(constraint, bodies, scene.bodies, width, height),
  );

  Matter.Composite.add(engine.world, [
    ...bodies,
    ...constraints.filter(Boolean),
    ...bounds(width, height),
  ]);

  const dynamicBodies = bodies.filter((body) => !body.isStatic);
  return { engine, dynamicBodies };
}

export function destroyWorld(engine) {
  Matter.World.clear(engine.world, false);
  Matter.Engine.clear(engine);
}

/** Fastest dynamic body's speed in px/s (matter speed is px per 16.666ms step). */
export function maxSpeed(dynamicBodies) {
  let top = 0;
  for (const body of dynamicBodies) {
    if (body.speed > top) top = body.speed;
  }
  return top * 60;
}

function toMatterBody(body, width, height) {
  const options = {
    isStatic: body.static,
    angle: ((body.angle ?? 0) * Math.PI) / 180,
    friction: 0.4,
    restitution: 0.25,
    label: body.id || body.type,
    plugin: { paperlive: { type: body.type } },
  };
  const cx = body.x * width;
  const cy = body.y * height;

  if (body.type === 'circle') {
    return Matter.Bodies.circle(cx, cy, body.r * Math.min(width, height), options);
  }
  const h = Math.max(body.h, body.type === 'ramp' ? RAMP_MIN_HEIGHT : body.h);
  return Matter.Bodies.rectangle(cx, cy, body.w * width, h * height, options);
}

function toMatterConstraint(constraint, matterBodies, sceneBodies, width, height) {
  const index = sceneBodies.findIndex((body) => body.id === constraint.body);
  if (index === -1) return null;
  const target = matterBodies[index];
  const point = { x: constraint.point.x * width, y: constraint.point.y * height };
  const length = Math.hypot(target.position.x - point.x, target.position.y - point.y);
  return Matter.Constraint.create({
    bodyB: target,
    pointA: point,
    stiffness: constraint.stiffness ?? 1,
    length,
  });
}

/** Invisible static walls just outside the frame so bodies never escape. */
function bounds(width, height) {
  const t = WALL_THICKNESS;
  const opts = { isStatic: true, label: '__bounds', plugin: { paperlive: { type: 'bounds' } } };
  return [
    Matter.Bodies.rectangle(width / 2, height + t / 2, width * 3, t, opts),
    Matter.Bodies.rectangle(-t / 2, height / 2, t, height * 3, opts),
    Matter.Bodies.rectangle(width + t / 2, height / 2, t, height * 3, opts),
  ];
}
