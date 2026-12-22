import { figures, normalizeOptions, scene, customScene, prepareCustomScene } from './geometry.mjs';
export { figures, normalizeOptions, project, projectBoxes, boxesFor, customScene } from './geometry.mjs';

const NS = 'http://www.w3.org/2000/svg';
const clocks = new WeakMap();
const fills = {
  top: 'var(--tessera-figure-top, Canvas)',
  left: 'var(--tessera-figure-left, Canvas)',
  right: 'var(--tessera-figure-right, Canvas)',
};
const pointsText = face => face.points.map(p => p.map(n => +n.toFixed(2)).join(',')).join(' ');
const escape = s => String(s).replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[c]);

function clockFor(win) {
  if (clocks.has(win)) return clocks.get(win);
  const active = new Set();
  let frame = null;
  const tick = time => {
    frame = null;
    for (const item of [...active]) if (!item.step(time)) active.delete(item);
    if (active.size && frame === null) frame = win.requestAnimationFrame(tick);
  };
  const clock = {
    wake(item) {
      active.add(item);
      if (frame === null) frame = win.requestAnimationFrame(tick);
    },
    sleep(item) {
      active.delete(item);
      if (!active.size && frame !== null) {
        win.cancelAnimationFrame(frame);
        frame = null;
      }
    },
  };
  clocks.set(win, clock);
  return clock;
}

/** Mount an independently disposable figure into an element. */
export function mount(host, initial = {}) {
  const doc = host?.ownerDocument;
  const win = doc?.defaultView;
  if (!win || !host.appendChild) throw new TypeError('Expected a browser element');
  let options = normalizeOptions(initial);
  let custom = options.boxes ? prepareCustomScene(options.boxes) : null;
  const svg = doc.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 400 320');
  svg.setAttribute('role', 'img');
  svg.setAttribute('tabindex', '0');
  svg.style.width = '100%';
  svg.style.aspectRatio = '5 / 4';
  svg.style.display = 'block';
  const media = win.matchMedia?.('(prefers-reduced-motion: reduce)');
  const clock = clockFor(win);
  let reduced = !!media?.matches, visible = !doc.hidden, destroyed = false;
  let target = [0, 0, 0], current = [0, 0, 0], last = null, start = null;
  let interacting = false;
  const polygons = [];
  let lastRead = null, lastReader = null;
  function describe(pointer) {
    const name = options.boxes ? `Custom scene, ${options.boxes.length} volumes`
      : { terrain: 'Terrain', stack: 'Layer stack', signal: 'Signal bars' }[options.figure];
    if (!pointer) return `${name}. Resting view.`;
    const horizontal = pointer[0] < -0.33 ? 'left' : pointer[0] > 0.33 ? 'right' : 'center';
    const vertical = pointer[1] < -0.33 ? 'upper' : pointer[1] > 0.33 ? 'lower' : 'middle';
    return `${name}. Response near the ${vertical} ${horizontal}.`;
  }
  function draw() {
    svg.setAttribute('aria-label', options.label);
    svg.style.colorScheme = options.theme === 'auto' ? '' : options.theme;
    const pointer = current[2] > 0.0001 ? current.slice(0, 2) : null;
    const strength = options.intensity * current[2];
    if (options.onRead) {
      const caption = describe(pointer);
      if (caption !== lastRead || options.onRead !== lastReader) {
        lastRead = caption;
        lastReader = options.onRead;
        options.onRead(caption);
      }
    } else { lastRead = null; lastReader = null; }
    const faces = custom ? custom(pointer, strength)
      : scene(options.figure, pointer, strength);
    while (polygons.length > faces.length) polygons.pop().remove();
    faces.forEach((face, i) => {
      let polygon = polygons[i];
      if (!polygon) {
        polygon = doc.createElementNS(NS, 'polygon');
        polygon.setAttribute('stroke', 'currentColor');
        polygon.setAttribute('stroke-width', 'var(--tessera-figure-stroke, 0.9)');
        polygon.setAttribute('stroke-linejoin', 'round');
        polygon.setAttribute('vector-effect', 'non-scaling-stroke');
        svg.appendChild(polygon);
        polygons.push(polygon);
      }
      polygon.setAttribute('fill', fills[face.side]);
      polygon.setAttribute('points', pointsText(face));
    });
  }
  const running = () => !destroyed && visible && !reduced;
  const item = {
    step(time) {
      if (!running()) { last = null; return false; }
      const dt = last === null ? 16 : Math.max(0, Math.min(64, time - last));
      last = time;
      if (options.play && !interacting) {
        if (start === null) start = time;
        const phase = (time - start) / 850;
        target = [Math.sin(phase), Math.cos(phase * 0.73) * 0.7, 1];
      }
      const k = 1 - Math.exp(-dt / 85);
      current = current.map((v, i) => v + (target[i] - v) * k);
      const settled = current.every((v, i) => Math.abs(v - target[i]) < 0.001);
      if (settled) current = [...target];
      draw();
      if (settled && (!options.play || interacting)) { last = null; return false; }
      return true;
    },
  };
  function wake() { if (running()) clock.wake(item); }
  function point(event) {
    if (!running()) return;
    const r = svg.getBoundingClientRect();
    if (!r.width || !r.height) return;
    interacting = true;
    const clamp = n => Math.max(-1, Math.min(1, n));
    target = [clamp((event.clientX - r.left) / r.width * 2 - 1),
      clamp((event.clientY - r.top) / r.height * 2 - 1), 1];
    wake();
  }
  function leave() {
    interacting = false;
    target = [0, 0, 0];
    start = null;
    wake();
  }
  function move(e) { if (e.pointerType !== 'touch' || e.buttons) point(e); }
  function key(e) {
    const directions = { ArrowLeft: [-0.2, 0], ArrowRight: [0.2, 0],
      ArrowUp: [0, -0.2], ArrowDown: [0, 0.2] };
    const delta = Object.hasOwn(directions, e.key) ? directions[e.key] : null;
    if (e.key === 'Escape') { leave(); return; }
    if (!delta || !running()) return;
    e.preventDefault();
    interacting = true;
    target = [Math.max(-1, Math.min(1, target[0] + delta[0])),
      Math.max(-1, Math.min(1, target[1] + delta[1])), 1];
    wake();
  }
  function syncMotion() {
    reduced = !!media?.matches;
    visible = !doc.hidden && inView;
    if (!running()) {
      clock.sleep(item); last = null; start = null;
      if (reduced) { target = [0, 0, 0]; current = [0, 0, 0]; interacting = false; draw(); }
    } else if (options.play || current[2] || interacting) wake();
  }
  let inView = true;
  const observer = win.IntersectionObserver ? new win.IntersectionObserver(entries => {
    if (destroyed || !entries.length) return;
    inView = entries[entries.length - 1].isIntersecting;
    syncMotion();
  }) : null;
  const events = { pointermove: move, pointerdown: point, pointerleave: leave,
    pointercancel: leave, pointerup: e => { if (e.pointerType === 'touch') leave(); },
    keydown: key, blur: leave };
  for (const [name, fn] of Object.entries(events)) svg.addEventListener(name, fn);
  media?.addEventListener?.('change', syncMotion);
  doc.addEventListener('visibilitychange', syncMotion);
  host.appendChild(svg);
  observer?.observe(svg);
  draw();
  if (options.play) wake();
  return {
    update(patch = {}) {
      if (destroyed) return;
      options = normalizeOptions({ ...options, ...patch });
      if (Object.hasOwn(patch, 'boxes')) custom = options.boxes ? prepareCustomScene(options.boxes) : null;
      start = null;
      draw();
      if (options.play || current[2] || interacting) wake();
      else clock.sleep(item);
    },
    destroy() {
      if (destroyed) return;
      destroyed = true;
      clock.sleep(item);
      observer?.disconnect();
      media?.removeEventListener?.('change', syncMotion);
      doc.removeEventListener('visibilitychange', syncMotion);
      for (const [name, fn] of Object.entries(events)) svg.removeEventListener(name, fn);
      svg.remove();
    },
  };
}

/** Serialize the resting figure as a portable, script-free SVG. */
export function toSvg(input = {}) {
  const o = normalizeOptions(input);
  const faces = o.boxes ? customScene(o.boxes, null, o.intensity) : scene(o.figure, null, o.intensity);
  const colors = { top: '#f1f5f9', left: '#dbe6ed', right: '#c4d5e0' };
  const polygons = faces.map(f => `<polygon points="${pointsText(f)}" fill="${colors[f.side]}" stroke="#334155" stroke-width="0.9" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`).join('');
  return `<svg xmlns="${NS}" viewBox="0 0 400 320" role="img" aria-label="${escape(o.label)}">${polygons}</svg>`;
}

/** Named entry points for the built-in figures. */
export const terrain = (host, options = {}) => mount(host, { ...options, figure: 'terrain', boxes: null });
export const stack = (host, options = {}) => mount(host, { ...options, figure: 'stack', boxes: null });
export const signal = (host, options = {}) => mount(host, { ...options, figure: 'signal', boxes: null });
