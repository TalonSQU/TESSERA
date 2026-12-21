# Interactive isometric figures

[Русский](FIGURES.md)

1. Identify purpose, size, states and source rights. Compare a static illustration
   with an interactive one. Choose motion when it helps the task.
2. Propose two compositions. After selection, describe volumes as
   `{x,y,z,w,d,h}` for position and positive width, depth and height. Use
   1–256 volumes with finite values within ±20. Preserve the scene source.
3. A simple SVG with a `viewBox` and rectangles can be imported. Paths, text,
   groups and transforms need manual reconstruction. Check proportions and
   rights. Avoid executing SVG content.
4. When TESSERA Interactive Figures is available, use `mount`, `adoptRectSvg`
   and `toSvg`. Otherwise prepare portable JSON and static SVG with the project
   tools. Obtain permission before installing dependencies.
5. Check the real preview, pointer, keyboard, reduced motion, light and dark
   themes, framing at maximum intensity and listener cleanup. Preserve source
   and verification results. Mark unverified environments.
