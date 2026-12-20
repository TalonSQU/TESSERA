import { mount, toSvg, customScene } from './index.mjs';
import { adoptRectSvg } from './adopt.mjs';
const byId = id => document.getElementById(id);
let play = false;
let customBoxes = JSON.parse(byId('boxes').value);
const options = () => ({ figure: byId('kind').value, intensity: Number(byId('strength').value),
  play, boxes: byId('kind').value === 'custom' ? customBoxes : null,
  label: byId('kind').selectedOptions[0].textContent + ' interactive figure' });
const figure = mount(byId('figure'), options());
function refresh() {
  const o = options();
  figure.update(o);
  byId('value').textContent = String(o.intensity);
  byId('snippet').textContent = `import { mount } from './index.mjs';\n\nconst figure = mount(document.querySelector('#figure'), {\n  ${o.boxes ? 'boxes: ' + JSON.stringify(o.boxes) : "figure: '" + o.figure + "'"},\n  intensity: ${o.intensity}, play: ${o.play}\n});\n// On unmount\nfigure.destroy();`;
}
byId('kind').addEventListener('change', refresh);
byId('strength').addEventListener('input', refresh);
function useBoxes(boxes) {
  customScene(boxes);
  customBoxes = boxes;
  byId('boxes').value = JSON.stringify(boxes, null, 2);
  byId('kind').value = 'custom';
  byId('import-status').textContent = 'Custom figure ready.';
  refresh();
}
byId('apply').addEventListener('click', () => {
  try { useBoxes(JSON.parse(byId('boxes').value)); }
  catch { byId('import-status').textContent = 'Invalid boxes. Use 1–256 finite boxes with positive dimensions.'; }
});
byId('svgfile').addEventListener('change', async e => {
  const file = e.target.files[0];
  if (!file) return;
  try {
    if (file.size > 65536) throw new Error();
    useBoxes(adoptRectSvg(await file.text()));
  } catch { byId('import-status').textContent = 'Unsupported SVG. Use a viewBox and simple self-closing rectangles.'; }
  e.target.value = '';
});
byId('play').addEventListener('click', () => {
  play = !play;
  byId('play').textContent = play ? 'Pause' : 'Play';
  byId('play').setAttribute('aria-pressed', String(play));
  refresh();
});
byId('theme').addEventListener('click', () => {
  const dark = document.documentElement.classList.toggle('dark');
  byId('theme').textContent = dark ? 'Light theme' : 'Dark theme';
  byId('theme').setAttribute('aria-pressed', String(dark));
});
byId('save').addEventListener('click', () => {
  const url = URL.createObjectURL(new Blob([toSvg(options())], { type: 'image/svg+xml' }));
  const a = document.createElement('a');
  a.href = url; a.download = `tessera-${options().figure}.svg`; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
byId('copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(byId('snippet').textContent); byId('status').textContent = 'Copied.'; }
  catch { byId('status').textContent = 'Select the example text to copy it.'; }
});
refresh();
