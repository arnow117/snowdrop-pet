/**
 * Touch targets inside the rendered frame.
 *
 * Coordinates are normalised against the 4:3 frame, x to the right and y
 * downwards, exactly like the ball positions in scene/projections.json.
 *
 * The ball is not listed with a fixed centre: its position comes from the
 * rendered projection of the frame that is on screen, so it stays exact
 * while the camera moves. Every other target was calibrated against the
 * rendered room: the glass wind chime in the upper right, the round nest
 * on the floor at the left, the head and the belly of the pet. When the
 * final frames land, check the numbers below once more; nothing else in
 * the player depends on them.
 *
 * Targets are tested in order, most specific first, so the small ball and
 * chime win over the large body regions.
 */

export const ASPECT = 4 / 3;

export const HOTSPOT_REGIONS = Object.freeze([
  Object.freeze({ name: 'ball', kind: 'circle', r: 0.105 }),
  Object.freeze({ name: 'chime', kind: 'ellipse', x: 0.761, y: 0.19, rx: 0.07, ry: 0.15 }),
  Object.freeze({ name: 'bed', kind: 'ellipse', x: 0.17, y: 0.83, rx: 0.13, ry: 0.1 }),
  Object.freeze({ name: 'head', kind: 'ellipse', x: 0.37, y: 0.28, rx: 0.075, ry: 0.085 }),
  Object.freeze({ name: 'head', kind: 'ellipse', x: 0.63, y: 0.28, rx: 0.075, ry: 0.085 }),
  Object.freeze({ name: 'head', kind: 'ellipse', x: 0.5, y: 0.36, rx: 0.21, ry: 0.23 }),
  Object.freeze({ name: 'body', kind: 'ellipse', x: 0.5, y: 0.72, rx: 0.22, ry: 0.22 }),
]);

/** Fallback ball centre when a frame carries no projection. */
export const DEFAULT_BALL = Object.freeze([0.5, 0.69]);

function insideEllipse(point, spot) {
  const dx = (point.x - spot.x) / spot.rx;
  const dy = (point.y - spot.y) / spot.ry;
  return dx * dx + dy * dy <= 1;
}

function insideCircle(point, spot) {
  const dx = (point.x - spot.x) * ASPECT;
  const dy = point.y - spot.y;
  return Math.hypot(dx, dy) <= spot.r;
}

/**
 * Find the hotspot under a normalised point.
 *
 * @param {number} x normalised 0..1 across the frame
 * @param {number} y normalised 0..1 down the frame
 * @param {{ ball?: [number, number], frame?: string }} [context] live ball centre and frame key
 * @returns {string | null} hotspot name or null
 */
function regionForFrame(region, frame) {
  if (!/^\d{2}$/.test(frame || '')) return region;
  const index = Number(frame);
  if (index > 24) return region;
  if (region.name === 'chime') {
    const x = index <= 12 ? 0.734 + index * (0.027 / 12) : 0.761 + (index - 12) * (0.017 / 12);
    return { ...region, x };
  }
  if (region.name === 'bed') {
    const x = index <= 12 ? 0.183 - index * (0.018 / 12) : 0.165 - (index - 12) * (0.002 / 12);
    return { ...region, x };
  }
  return region;
}

export function hitTest(x, y, context = {}) {
  if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
  const ball = Array.isArray(context.ball) ? context.ball : DEFAULT_BALL;

  for (const region of HOTSPOT_REGIONS) {
    const spot =
      region.name === 'ball'
        ? { kind: 'circle', x: ball[0], y: ball[1], r: region.r }
        : regionForFrame(region, context.frame);
    const hit = spot.kind === 'circle' ? insideCircle({ x, y }, spot) : insideEllipse({ x, y }, spot);
    if (hit) return region.name;
  }
  return null;
}

/**
 * The command a hotspot maps to.
 *
 * The nest is a toggle: it puts the pet to sleep, and a second tap on it
 * wakes the pet up again. While the pet sleeps, touching the pet or the
 * ball wakes it right away.
 *
 * @param {string} hotspot
 * @param {boolean} isAsleep
 * @returns {string | null} command name
 */
export function commandForHotspot(hotspot, isAsleep) {
  switch (hotspot) {
    case 'head':
    case 'body':
      return isAsleep ? 'wake' : 'greet';
    case 'ball':
      return isAsleep ? 'wake' : 'play';
    case 'chime':
      return 'chime';
    case 'bed':
      return isAsleep ? 'wake' : 'sleep';
    default:
      return null;
  }
}
