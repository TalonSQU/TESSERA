import test from 'node:test';
import assert from 'node:assert/strict';
import { project, normalizeOptions, scene, figures, customScene, prepareCustomScene } from '../geometry.mjs';

test('projection preserves vertical direction and isometric symmetry', () => {
  assert.deepEqual(project(0, 0, 0), [0, 0]);
  assert.equal(project(2, 1, 0)[1], project(1, 2, 0)[1]);
  assert.equal(project(0, 0, 2)[1], -2);
});

test('options are bounded and invalid values fall back safely', () => {
  assert.equal(normalizeOptions({ intensity: 9 }).intensity, 1);
  assert.equal(normalizeOptions({ intensity: NaN }).intensity, 0.5);
  assert.equal(normalizeOptions({ figure: '__proto__' }).figure, 'terrain');
});

test('every figure has finite geometry and responds to a pointer', () => {
  for (const name of figures) {
    const rest = scene(name, null, 0.5);
    const active = scene(name, [0.8, -0.5], 0.5);
    assert.ok(rest.length > 0);
    assert.ok(rest.every(face => face.points.every(p => p.every(Number.isFinite))));
    assert.notDeepEqual(active, rest, name);
    assert.deepEqual(scene(name, [0.8, -0.5], 0), scene(name, null, 0), name);
  }
});

test('all sampled poses stay inside the viewBox with a safety margin', () => {
  for (const name of figures) for (const intensity of [0, 0.5, 1]) {
    for (let x = -1; x <= 1; x += 0.25) for (let y = -1; y <= 1; y += 0.25) {
      for (const face of scene(name, [x, y], intensity)) for (const [u, v] of face.points) {
        assert.ok(u >= 12 && u <= 388 && v >= 12 && v <= 308, `${name}: ${u}, ${v}`);
      }
    }
  }
});

test('custom scenes fit large coordinates and reject invalid boxes', () => {
  const boxes = [{ x: 10, y: -8, z: 2, w: 4, d: 3, h: 2 }];
  for (const pointer of [null, [-1,-1], [1,1], [0,0]]) {
    const points = customScene(boxes, pointer, 1).flatMap(f => f.points);
    assert.ok(points.every(([x,y]) => x >= 12 && x <= 388 && y >= 12 && y <= 308));
  }
  assert.throws(() => customScene([{ ...boxes[0], w: -1 }]));
  assert.throws(() => customScene(Array(257).fill(boxes[0])));
});

test('prepared custom scenes match direct rendering and snapshot input', () => {
  const boxes = [{ x: 1, y: -2, z: 0, w: 2, d: 3, h: 1 }];
  const prepared = prepareCustomScene(boxes);
  for (const pointer of [null, [0, 0], [-1, 0.8]]) {
    assert.deepEqual(prepared(pointer, 0.8), customScene(boxes, pointer, 0.8));
  }
  const original = prepared([0, 0], 1);
  boxes[0].h = 9;
  boxes.push({ x: 0, y: 0, z: 0, w: 1, d: 1, h: 1 });
  assert.deepEqual(prepared([0, 0], 1), original);
  assert.notDeepEqual(prepareCustomScene(boxes)([0, 0], 1), original);
});
