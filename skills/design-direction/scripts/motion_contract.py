"""Advisory review of declared motion; not runtime or WCAG certification."""

def review(items):
    if not isinstance(items, list) or not items or len(items) > 1000:
        raise ValueError("INVALID_INVENTORY")
    seen = set()
    findings = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("INVALID_ITEM")
        name = item.get("id")
        trigger = item.get("trigger")
        duration = item.get("duration_ms")
        if not isinstance(name, str) or not name.strip() or len(name) > 256 or name in seen:
            raise ValueError("INVALID_ID")
        seen.add(name)
        if trigger not in ("interaction", "indirect", "automatic", "auto_update"):
            raise ValueError("INVALID_TRIGGER")
        if type(duration) is not int or duration < 0:
            raise ValueError("INVALID_DURATION")
        for key in ("essential", "parallel_content", "gpu_required", "pause_stop_hide", "reduced_motion", "fallback", "frequency_control"):
            if type(item.get(key)) is not bool:
                raise ValueError("INVALID_FLAG:" + key)
        reason = item.get("essential_reason")
        justified = item["essential"] and isinstance(reason, str) and bool(reason.strip())
        if item["essential"] and not justified:
            findings.append((name, "ESSENTIAL_REASON_MISSING"))
        if not justified:
            if trigger in ("interaction", "indirect") and not item["reduced_motion"]:
                findings.append((name, "REDUCED_MOTION_MISSING"))
            needs_control = trigger == "auto_update" or (trigger in ("automatic", "indirect") and duration > 5000)
            controlled = item["pause_stop_hide"] or (trigger == "auto_update" and item["frequency_control"])
            if item["parallel_content"] and needs_control and not controlled:
                findings.append((name, "CONTROL_MISSING"))
        if item["gpu_required"] and not item["fallback"]:
            findings.append((name, "GPU_FALLBACK_MISSING"))
    return {"findings": findings, "runtime": "NOT_VERIFIED", "coverage": "NOT_VERIFIED"}
