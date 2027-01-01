# Screenshot measurement control

[Русский](README.md)

Source `51126401b4966bb02ba2f51327bf7363106f3836`, page
`tools/interactive-figures/demo.html`. Chrome 159.0.8154.113 on Windows,
headless, 1024 × 768 window, separate temporary profile per run, local HTTP.
`before.png` and `control.png` use the same source. For `after.png`, the HTML
copy changes the background from `#edf1f3` to `#e0e9ed`.

SHA-256 of Windows working-tree HTML bytes before and after the change
`5198404e5b6508ed2bbd806ce338e1d6fba4c84e9b301fa66f1024fa026df3e8`
and `7a99d24a39b532237417a482254e731513461e2c7d15a03adf3b9a62a045da7c`.
At threshold 0 the control changed 28 pixels and the variant changed 283447.
The two result files contain screenshot hashes and bounds. Original PNGs are
retained locally by the operator. Supply them to `scripts/visual_diff.py` to replay
the measurement. CI checks recorded result consistency and independent synthetic
examples. A new capture in CI is NOT_VERIFIED.
Capture order and conditions are operator observations. Build authenticity,
the cause of each difference and design quality are NOT_VERIFIED.
