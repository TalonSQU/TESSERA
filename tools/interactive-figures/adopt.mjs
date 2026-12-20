import { validateBoxes } from './geometry.mjs';

// Deliberately small SVG subset. No markup is inserted into a document.
function attributes(source, allowed) {
  const result = Object.create(null);
  let rest = source;
  while (rest.trim()) {
    const m = /^\s+([A-Za-z][\w:-]*)\s*=\s*(?:"([^"<>]*)"|'([^'<>]*)')/.exec(rest);
    if (!m || !allowed.includes(m[1]) || Object.hasOwn(result, m[1])) throw new Error('Unsupported SVG attribute');
    result[m[1]] = m[2] ?? m[3];
    rest = rest.slice(m[0].length);
  }
  return result;
}
function number(s, fallback) {
  if (s === undefined && fallback !== undefined) return fallback;
  if (typeof s !== 'string' || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(s)) throw new Error('Expected unitless number');
  const n = Number(s);
  if (!Number.isFinite(n)) throw new Error('Invalid number');
  return n;
}
export function adoptRectSvg(source) {
  if (typeof source !== 'string' || source.length > 65536) throw new Error('SVG exceeds limit');
  const root = /^\s*<svg\b([^<>]*)>([\s\S]*)<\/svg>\s*$/.exec(source);
  if (!root) throw new Error('Expected an SVG with rectangles');
  const a = attributes(root[1], ['viewBox', 'xmlns', 'width', 'height']);
  if (a.xmlns && a.xmlns !== 'http://www.w3.org/2000/svg') throw new Error('Invalid namespace');
  const view = (a.viewBox ?? '').trim().split(/[\s,]+/).map(s => number(s));
  if (view.length !== 4 || view[2] <= 0 || view[3] <= 0) throw new Error('Expected a positive viewBox');
  const [vx, vy, vw, vh] = view;
  const scale = 8 / Math.max(vw, vh);
  let rest = root[2];
  const boxes = [];
  while (rest.trim()) {
    const rect = /^\s*<rect\b([^<>]*?)\/>/.exec(rest);
    if (!rect || boxes.length >= 256) throw new Error('Only self-closing rectangles are supported');
    const r = attributes(rect[1], ['x', 'y', 'width', 'height', 'fill', 'stroke']);
    for (const key of ['fill', 'stroke']) {
      if (r[key] !== undefined && !/^(?:#[\da-fA-F]{3,8}|none|currentColor)$/.test(r[key])) throw new Error('Unsupported paint');
    }
    if (r.fill === 'none') throw new Error('Unfilled rectangles are unsupported');
    const x = number(r.x, 0), y = number(r.y, 0), w = number(r.width), h = number(r.height);
    if (w <= 0 || h <= 0 || x < vx || y < vy || x + w > vx + vw || y + h > vy + vh) {
      throw new Error('Rectangle outside viewBox');
    }
    boxes.push({ x: (x - vx) * scale - 4, y: 0, z: (vy + vh - y - h) * scale,
      w: w * scale, d: Math.min(w, h) * scale * 0.22, h: h * scale });
    rest = rest.slice(rect[0].length);
  }
  return validateBoxes(boxes);
}
