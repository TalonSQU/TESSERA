import test from 'node:test';
import assert from 'node:assert/strict';
import { adoptRectSvg } from '../adopt.mjs';
test('adopts a bounded rectangle SVG into scene data', () => {
  const boxes = adoptRectSvg('<svg viewBox="0 0 100 100"><rect x="10" y="20" width="30" height="40"/></svg>');
  assert.equal(boxes.length, 1);
  assert.ok(boxes[0].w > 0 && boxes[0].h > 0 && boxes[0].d > 0);
});
test('rejects unsupported SVG and active content', () => {
  for (const body of ['<script>alert(1)</script>', '<path d="M0 0"/>',
    '<rect width="1" height="1" fill="none"/>',
    '<rect width="1" height="1" onclick="x()"/>', '<rect width="1" height="1" transform="scale(2)"/>']) {
    assert.throws(() => adoptRectSvg(`<svg viewBox="0 0 10 10">${body}</svg>`));
  }
});
