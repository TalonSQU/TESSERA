# Motion contract

[Русский — оригинал](MOTION_CONTRACT.md) | **English — translation**

Optional function `scripts/motion_contract.py:review(items)` reviews a declared inventory (1–1000 entries). Fields: id (up to 256 characters), trigger (interaction, indirect, automatic, auto_update), duration_ms (integer >=0), booleans essential, parallel_content, gpu_required, pause_stop_hide, reduced_motion, fallback, frequency_control; essential_reason justifies an exception. indirect means indirect interaction such as hover/focus/scroll. Duration includes repetitions. Do not substitute false for unknown.

Findings are id/code pairs. An empty list is not PASS: runtime and coverage are always NOT_VERIFIED. Essential rationale is not semantically verified. This is conservative advice, not WCAG certification. Separately record exact build, independent effect inventory, reduced motion, controls, keyboard, interruption, GPU fallback, frames and resources in Evidence Core. Do not claim conformance from declarations.

Sources: [WCAG 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html), [WCAG 2.3.3 (AAA)](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html). No dependencies, file reads or GUI execution.
