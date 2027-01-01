# Narrow viewport smoke check

[Русский](NARROW_SMOKE.md)

`python scripts/narrow_browser_smoke.py --site <static-directory> --browser <absolute-chromium-executable> --element-id <html-id>` copies a static site containing `index.html` to a temporary directory. Chromium runs with a new temporary profile. The check measures visibility and nonzero element size in a 390 × 844 viewport. JSON includes dimensions, user agent and status. Exit codes are 0 PASS, 1 FAIL, 2 NOT_VERIFIED.

Use `--entry demo.html` for another file at the site root. Use a trusted stable site without secrets and an installed Chromium. Redirected paths and detected browser profile markers are rejected. The copy is limited to 1000 entries and 32 MiB. The owner's profile is not used. DNS restrictions do not provide OS network isolation. The check accounts for rectangular ancestor clipping. Occlusion by other elements, visual quality and physical devices require separate review. The temporary directory is removed afterwards.
