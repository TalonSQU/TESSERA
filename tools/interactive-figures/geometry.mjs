// Pure geometry shared by the DOM renderer and server-side tooling.
export const figures = Object.freeze(['terrain', 'stack', 'signal']);

export function project(x, y, z) {
  return [(x - y) * Math.sqrt(3) / 2, (x + y) / 2 - z];
}

export function normalizeOptions(options = {}) {
  const o = options && typeof options === 'object' ? options : {};
  return {
    figure: figures.includes(o.figure) ? o.figure : 'terrain',
    intensity: Number.isFinite(o.intensity) ? Math.max(0, Math.min(1, o.intensity)) : 0.5,
    play: o.play === true,
    theme: ['auto', 'light', 'dark'].includes(o.theme) ? o.theme : 'auto',
    onRead: typeof o.onRead === 'function' ? o.onRead : null,
    label: typeof o.label === 'string' && o.label.trim() ? o.label : 'Interactive isometric figure',
    boxes: o.boxes == null ? null : validateBoxes(o.boxes),
  };
}

const clamp = n => Math.max(-1, Math.min(1, n));

// A scene is a list of axis-aligned boxes in world coordinates.
export function boxesFor(name, pointer = null, intensity = 0.5) {
  const strength = normalizeOptions({ intensity }).intensity;
  const p = Array.isArray(pointer) && pointer.length === 2 && pointer.every(Number.isFinite)
    ? pointer.map(clamp) : null;
  const boxes = [];
  if (name === 'stack') {
    for (let i = 0; i < 5; i++) {
      const shift = p ? strength * (1 - p[1]) * (i / 4) * 0.65 : 0;
      boxes.push({ x: -1.9 + shift, y: -1.9 - shift, z: i * (0.65 + shift * 0.18),
        w: 3.8, d: 3.8, h: 0.22 });
    }
  } else if (name === 'signal') {
    for (let i = 0; i < 13; i++) {
      const t = (i - 6) / 6;
      const response = p ? strength * Math.exp(-7 * (t - p[0]) ** 2) * (1.3 + p[1] * 0.5) : 0;
      boxes.push({ x: (i - 6) * 0.58, y: -0.5, z: 0, w: 0.4, d: 1,
        h: 0.45 + 0.55 * (1 + Math.cos(i * 0.85)) / 2 + response * 1.15 });
    }
  } else {
    for (let x = 0; x < 7; x++) for (let y = 0; y < 7; y++) {
      const sx = (x - y) / 6;
      const sy = (x + y - 6) / 6;
      const response = p ? strength * Math.exp(-5 * ((sx - p[0]) ** 2 + (sy - p[1]) ** 2)) : 0;
      boxes.push({ x: (x - 3) * 0.78, y: (y - 3) * 0.78, z: 0, w: 0.64, d: 0.64,
        h: 0.22 + 0.42 * Math.cos(x * 0.7) ** 2 * Math.cos(y * 0.7) ** 2 + response * 2.5 });
    }
  }
  return boxes;
}

// Validate imported scene data before projecting it. Bounds keep rendering predictable.
export function validateBoxes(input) {
  if (!Array.isArray(input) || !input.length || input.length > 256) throw new RangeError('Expected 1–256 boxes');
  return input.map(b => {
    if (!b || !['x','y','z','w','d','h'].every(k => Number.isFinite(b[k]) && Math.abs(b[k]) <= 20)
      || b.w <= 0 || b.d <= 0 || b.h <= 0) throw new TypeError('Invalid box');
    return { x: b.x, y: b.y, z: b.z, w: b.w, d: b.d, h: b.h };
  });
}

export function projectBoxes(input) {
  const boxes = validateBoxes(input);
  const screen = (x, y, z) => {
    const [u, v] = project(x, y, z);
    return [200 + u * 26, 160 + v * 26];
  };
  const faces = [];
  for (const b of [...boxes].sort((a, c) =>
    (a.x + a.y + (a.w + a.d) / 2 + a.z * 0.12) -
    (c.x + c.y + (c.w + c.d) / 2 + c.z * 0.12))) {
    const { x, y, z, w, d, h } = b;
    const a = screen(x, y, z + h), c = screen(x + w, y, z + h);
    const e = screen(x + w, y + d, z + h), f = screen(x, y + d, z + h);
    const lowE = screen(x + w, y + d, z), lowC = screen(x + w, y, z), lowF = screen(x, y + d, z);
    faces.push({ side: 'right', points: [c, e, lowE, lowC] },
      { side: 'left', points: [f, e, lowE, lowF] }, { side: 'top', points: [a, c, e, f] });
  }
  return faces;
}

// Prepare a snapshot and fit it against its maximum possible lift.
export function prepareCustomScene(input) {
  const boxes = validateBoxes(input);
  const envelope = boxes.map(b => ({ ...b, h: Math.min(20, b.h + 1.5) }));
  const points = [...projectBoxes(boxes), ...projectBoxes(envelope)].flatMap(f => f.points);
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minY = Math.min(...ys), maxY = Math.max(...ys);
  const scale = Math.min(360 / Math.max(1, maxX - minX), 280 / Math.max(1, maxY - minY));
  const fit = ([x, y]) => [200 + (x - (minX + maxX) / 2) * scale,
    160 + (y - (minY + maxY) / 2) * scale];
  return function renderCustomScene(pointer = null, intensity = 0.5) {
    const strength = normalizeOptions({ intensity }).intensity;
    const p = Array.isArray(pointer) && pointer.length === 2 && pointer.every(Number.isFinite)
      ? [200 + 200 * clamp(pointer[0]), 160 + 160 * clamp(pointer[1])] : null;
    const posed = boxes.map(b => {
      if (!p) return b;
      const [u,v] = project(b.x + b.w / 2, b.y + b.d / 2, b.z + b.h);
      const [x,y] = fit([200 + u * 26, 160 + v * 26]);
      const lift = 1.5 * strength * Math.exp(-((x-p[0])**2 + (y-p[1])**2) / 6000);
      return { ...b, h: Math.min(20, b.h + lift) };
    });
    return projectBoxes(posed).map(f => ({ side: f.side, points: f.points.map(fit) }));
  };
}

export function customScene(input, pointer = null, intensity = 0.5) {
  return prepareCustomScene(input)(pointer, intensity);
}

export function scene(name, pointer = null, intensity = 0.5) {
  // Fixed camera framing for each figure, including its strongest pose.
  const [cx, cy, zoom] = name === 'stack' ? [229, 111, 1.2]
    : name === 'signal' ? [204.5, 122.7, 1.4] : [200, 127.5, 1.22];
  return projectBoxes(boxesFor(name, pointer, intensity)).map(face => ({
    side: face.side,
    points: face.points.map(([x, y]) => [200 + (x - cx) * zoom, 160 + (y - cy) * zoom]),
  }));
}
