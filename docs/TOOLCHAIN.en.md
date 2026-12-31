# Working with tools

[Русский — оригинал](TOOLCHAIN.md) | [English](TOOLCHAIN.en.md)

TESSERA selects the smallest tool suitable for the task. Its own checks run locally on Python without external packages. Browser engines, rendering and active scanning require their respective engines and separate environment verification.

## Workflow

1. Run `python -B tools/toolchain.py` for an overview or `python -B tools/toolchain.py --capability accessibility` to select by task. Repeat `--capability` or use `--tool`.
2. Check scope, permissions, source and actual tool version. `OBSERVED` means only a PATH name, package metadata, module or repository file was found. It does not establish trust, execution or client installation. npm and MCP installation detection is currently unavailable.
3. Prefer an existing local helper. For an external engine, prepare a bounded plan and check dependencies and permissions. The planner installs and executes nothing.
4. Record results and limitations in the existing Evidence Core when applicable. Check actual output separately from exit status. Active scans and load tests require an authorized target and budget.

## Local helpers

```text
python -B tools/web_quality_report.py --format axe --input <axe.json> --fail-on-violations
python -B tools/web_quality_report.py --format lighthouse --input <lhr.json> --minimum performance=0.9
python -B tools/access_log_summary.py --input <authorized-access.log>
```

The first helper reads existing JSON. Lighthouse requires an LHR collection report. Exit 0 means a valid report or a requested threshold met, 1 means a threshold failed, and 2 means invalid input or insufficient evidence for the threshold. Without a threshold the result is not PASS. Incomplete axe checks need review. The hash binds the report to input bytes and does not authenticate the source.

The log analyzer counts statuses, methods and response bytes. It omits addresses, URLs, headers and usernames. It supports the usual Nginx combined format and marks unparsed lines PARTIAL. Use a separately authorized analyzer for time series and detailed analytics. The helper rejects links and detected file identity changes during reading. It does not establish an atomic snapshot or source authenticity.

## Tool map

| Tool | Use and boundaries |
| --- | --- |
| [Playwright MCP](https://playwright.dev/docs/getting-started-mcp) | Agent browser control. Verify client connection and permissions separately. |
| [Playwright Test](https://playwright.dev/docs/test-assertions) | Functional and visual tests. TESSERA has a bounded capture helper in `ui_capture.py`. |
| [Chrome DevTools](https://developer.chrome.com/docs/devtools/overview) | Browser and performance diagnostics. |
| [Lighthouse CI](https://github.com/GoogleChrome/lighthouse-ci) | Collect and compare reports. The local adapter reads LHR. |
| [axe-core](https://github.com/dequelabs/axe-core) | Automated accessibility checks. The adapter reads results and identifies incomplete cases. |
| [ComfyUI](https://github.com/comfy-org/comfyui) | Optional generation. Review models and rights, and label synthetic content. |
| [Blender](https://docs.blender.org/manual/en/latest/render/) | 3D rendering with reviewed scenes and resources. |
| [GIMP](https://www.gimp.org/) | Manual raster editing. Check Real Asset Composer first for repeatable edits. |
| [Inkscape](https://inkscape.org/) | Vector graphics. Check external SVG references. |
| [Pillow](https://pillow.readthedocs.io/) | Batch processing. Optional dependency of Photo Collage Print. |
| [OpenCV](https://docs.opencv.org/4.x/) | Optional image and geometry analysis. Verify results independently. |
| [Sharp](https://sharp.pixelplumbing.com/) | Image optimization in a Node project. Check its lockfile. |
| [Fabric.js](https://fabricjs.com/) | Interactive canvas editing in the consuming project. |
| [Three.js](https://threejs.org/docs/) | Browser 3D preview. Check resources and compatibility. |
| [SQLite](https://www.sqlite.org/whentouse.html) | Local data. Test on copies. |
| [GoAccess](https://goaccess.io/) | Log analysis. A local script handles basic summaries. |
| [OWASP ZAP](https://www.zaproxy.org/docs/automate/automation-framework/) | Security checks. Active mode requires an authorized target. |
| [k6](https://grafana.com/docs/k6/latest/) | Load tests with an explicit budget. |
| TESSERA | Skills and routing. Verify actual client activation separately. |

The map describes options. This change does not establish installation, integration or execution of the engines. Free software does not cover compute, storage or model and asset licensing.
