import test from 'node:test';
import assert from 'node:assert/strict';
import { mount, toSvg } from '../index.mjs';
import { projectBoxes } from '../geometry.mjs';

class Element {
  constructor(doc) { this.ownerDocument = doc; this.children = []; this.attrs = {}; this.events = new Map(); this.style = {}; }
  setAttribute(k,v) { this.attrs[k] = String(v); }
  appendChild(el) { this.children.push(el); el.parent = this; return el; }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter(x => x !== this); }
  addEventListener(k,f) { this.events.set(k,f); }
  removeEventListener(k) { this.events.delete(k); }
  getBoundingClientRect() { return { left: 0, top: 0, width: 400, height: 320 }; }
}
function environment(reduced = false) {
  let next = 0;
  const frames = new Map();
  const mediaEvents = new Map(), docEvents = new Map();
  const media = { matches: reduced, addEventListener: (k, f) => mediaEvents.set(k, f),
    removeEventListener: k => mediaEvents.delete(k) };
  let intersection;
  const win = { matchMedia: () => media, requestAnimationFrame: f => { frames.set(++next,f); return next; },
    cancelAnimationFrame: id => frames.delete(id), IntersectionObserver: class {
      constructor(callback) { intersection = callback; }
      observe() {}
      disconnect() { intersection = null; }
    } };
  const doc = { defaultView: win, hidden: false, createElementNS() { return new Element(doc); },
    addEventListener: (k, f) => docEvents.set(k, f), removeEventListener: k => docEvents.delete(k) };
  return { doc, frames, media, mediaEvents, docEvents, intersect: visible => intersection?.([{ isIntersecting: visible }]),
    host: new Element(doc) };
}
test('mount updates and destroys only its own SVG and cancels pending frames', () => {
  const { host, frames } = environment();
  const fig = mount(host, { play: true });
  assert.equal(host.children.length, 1);
  assert.equal(frames.size, 1);
  fig.update({ figure: 'stack', play: false });
  fig.destroy(); fig.destroy();
  assert.equal(host.children.length, 0);
  assert.equal(frames.size, 0);
});
test('reduced motion prevents autoplay and pointer animation', () => {
  const { host, frames } = environment(true);
  const fig = mount(host, { play: true });
  const svg = host.children[0];
  svg.events.get('pointermove')({ clientX: 350, clientY: 100, pointerType: 'mouse' });
  assert.equal(frames.size, 0);
  fig.destroy();
});

test('visibility changes suspend and resume autoplay; destroy removes listeners', () => {
  const { host, doc, frames, docEvents, mediaEvents } = environment();
  const fig = mount(host, { play: true });
  assert.equal(frames.size, 1);
  doc.hidden = true;
  docEvents.get('visibilitychange')();
  assert.equal(frames.size, 0);
  doc.hidden = false;
  docEvents.get('visibilitychange')();
  assert.equal(frames.size, 1);
  fig.destroy();
  assert.equal(frames.size, 0);
  assert.equal(docEvents.size, 0);
  assert.equal(mediaEvents.size, 0);
});

test('offscreen figures suspend until they intersect again', () => {
  const { host, frames, intersect, doc, docEvents } = environment();
  const fig = mount(host, { play: true });
  intersect(false);
  assert.equal(frames.size, 0);
  doc.hidden = true;
  docEvents.get('visibilitychange')();
  intersect(true);
  assert.equal(frames.size, 0);
  doc.hidden = false;
  docEvents.get('visibilitychange')();
  assert.equal(frames.size, 1);
  fig.destroy();
  intersect(true);
  assert.equal(frames.size, 0);
});

test('changing reduced motion stops and resumes autoplay', () => {
  const { host, frames, media, mediaEvents } = environment();
  const fig = mount(host, { play: true });
  media.matches = true;
  mediaEvents.get('change')();
  assert.equal(frames.size, 0);
  media.matches = false;
  mediaEvents.get('change')();
  assert.equal(frames.size, 1);
  fig.destroy();
});
test('export escapes labels and rejects invalid geometry', () => {
  assert.match(toSvg({ label: '<unsafe>' }), /&lt;unsafe&gt;/);
  assert.throws(() => projectBoxes([{ x: Infinity }]));
});
test('figures share a frame and idle after pointer leaves', () => {
  const { host, doc, frames } = environment();
  const second = new Element(doc);
  const a = mount(host), b = mount(second);
  const svg = host.children[0];
  const before = svg.children.map(p => p.attrs.points).join('|');
  svg.events.get('pointermove')({ clientX: 330, clientY: 100, pointerType: 'mouse' });
  second.children[0].events.get('pointermove')({ clientX: 80, clientY: 80, pointerType: 'mouse' });
  assert.equal(frames.size, 1);
  function tick(t) {
    const pending = [...frames.values()]; frames.clear();
    for (const f of pending) f(t);
  }
  tick(16);
  assert.notEqual(svg.children.map(p => p.attrs.points).join('|'), before);
  svg.events.get('pointerleave')();
  second.children[0].events.get('pointerleave')();
  for (let t = 32; t < 2000 && frames.size; t += 16) tick(t);
  assert.equal(frames.size, 0);
  a.destroy(); b.destroy();
});

test('custom figures can replace and clear their scene', () => {
  const { host } = environment();
  const figure = mount(host, { boxes: [{ x: 0, y: 0, z: 0, w: 1, d: 1, h: 1 }] });
  const svg = host.children[0];
  assert.equal(svg.children.length, 3);
  figure.update({ boxes: [{ x: 0, y: 0, z: 0, w: 1, d: 1, h: 1 }, { x: 2, y: 0, z: 0, w: 1, d: 1, h: 1 }] });
  assert.equal(svg.children.length, 6);
  figure.update({ boxes: null, figure: 'stack' });
  assert.equal(svg.children.length, 15);
  figure.destroy();
});

test('themes and captions update without repeating identical descriptions', () => {
  const { host, frames } = environment();
  const captions = [];
  const fig = mount(host, { theme: 'dark', onRead: text => captions.push(text) });
  const svg = host.children[0];
  assert.equal(svg.style.colorScheme, 'dark');
  assert.match(captions[0], /Resting view/);
  svg.events.get('pointermove')({ clientX: 390, clientY: 10, pointerType: 'mouse' });
  for (let t = 16; t < 1000 && frames.size; t += 16) {
    const pending = [...frames.values()]; frames.clear();
    for (const tick of pending) tick(t);
  }
  assert.match(captions.at(-1), /upper right/);
  const count = captions.length;
  fig.update({ theme: 'light' });
  assert.equal(svg.style.colorScheme, 'light');
  assert.equal(captions.length, count);
  fig.update({ theme: 'auto', onRead: null });
  assert.equal(svg.style.colorScheme, '');
  fig.destroy();
});

test('named factories mount their corresponding figures', async () => {
  const { terrain, stack, signal } = await import('../index.mjs');
  for (const [factory, count] of [[terrain, 147], [stack, 15], [signal, 39]]) {
    const { host } = environment();
    const figure = factory(host);
    assert.equal(host.children[0].children.length, count);
    figure.destroy();
    assert.equal(host.children.length, 0);
  }
});
