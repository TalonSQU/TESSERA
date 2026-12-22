# TESSERA interactive figures

[Русский](README.md)

Experimental SVG module for interface developers. Three original figures
`terrain`, `stack`, and `signal` respond to pointer and arrow-key input.
Custom scenes consist of rectangular volumes.

## Preview

From the repository root, start the server and open
`http://127.0.0.1:8765/demo.html`.

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory tools/interactive-figures
```

Choose a figure, adjust intensity, theme and playback. The Create or import a
figure section edits JSON and imports simple SVG. Export a static SVG or copy
an integration example. Files stay local.

## Integration

Import from source or install the local directory as the
`@tessera/interactive-figures` dependency. The experimental package has not been
published to npm. A separate React entry has an optional React 18+ peer.

```js
import { mount, toSvg } from './index.mjs';
const figure = mount(document.querySelector('#figure'), {
  figure: 'terrain', intensity: 0.6, play: false, label: 'Terrain'
});
figure.update({ figure: 'stack', intensity: 0.8 });
figure.destroy();
const staticSvg = toSvg({ figure: 'signal' });
```

```jsx
import { Figure } from '@tessera/interactive-figures/react';
<Figure figure="stack" intensity={0.6} label="Layers" />
```

Set `--tessera-figure-top`, `--tessera-figure-left`,
`--tessera-figure-right`, and `--tessera-figure-stroke` for colors and stroke
width. Lines inherit the text color. The system reduced-motion preference
disables movement. Without IntersectionObserver, offscreen suspension depends
on tab visibility. Offscreen suspension is unavailable in that case.

## Creation and import

`boxes` accepts 1–256 objects `{x,y,z,w,d,h}` with finite coordinates in
±20 and positive dimensions. Supplying `boxes` selects the custom scene.
`adoptRectSvg` accepts an SVG with a `viewBox` and simple self-closing
`rect` elements without transforms. Original colors are discarded. `fill="none"` is rejected. Paths,
text, groups, rounded corners and external references are rejected. Complex
drawings require manual scene reconstruction.

```js
import { adoptRectSvg } from './adopt.mjs';
import { mount } from './index.mjs';
const boxes = adoptRectSvg(svgText);
const figure = mount(document.querySelector('#figure'), { boxes });
```

## Checks and boundaries

`node --test tools/interactive-figures/test/*.test.mjs` checks geometry,
import, lifecycle and reduced motion. The React client lifecycle passed in an isolated DOM. Verification in an application, with a screen reader and on mobile devices remains pending. The module is distributed
in the source repository and is outside the skills catalog ZIP for now.
User-task comparisons remain pending. See the
[research register](../../docs/RESEARCH_REGISTER.en.md) for decisions and the
evaluation plan.

The [roadmap](../../docs/INTERACTIVE_FIGURES_ROADMAP.en.md) explains how to continue.

## Color scheme and descriptions

The theme option accepts auto, light or dark. Auto inherits the page color
scheme. CSS color variables take precedence. onRead receives a description
on mount and when the interaction region changes. Identical descriptions are
deduplicated. Playback may change descriptions automatically. Connect output
to an appropriate interface region with announcement frequency in mind.

    mount(element, { theme: 'dark', onRead: text => { caption.textContent = text; } });

Descriptions are in English. Localization and screen-reader testing remain open.

Named functions terrain, stack and signal and React components Terrain, Stack
and Signal are available for the built-in figures. The generic Figure remains
available.

    import { Terrain } from '@tessera/interactive-figures/react';
    <Terrain theme="auto" intensity={0.7} onRead={text => console.log(text)} />
