#!/usr/bin/env python3
"""Plan a deterministic, one-to-one assignment for rectangular photo slots."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys

import validate_template as templates
from extract_slots import bounds_overlap
from source_inventory import inspect_sources


def minimum_assignment(costs):
    """Return a minimum-cost square assignment using the Hungarian algorithm."""
    n = len(costs)
    if not 1 <= n <= 20 or any(len(row) != n or any(type(c) is not int or c < 0 for c in row) for row in costs):
        raise ValueError('ASSIGNMENT_COSTS')
    u, v, p, way = [0] * (n + 1), [0] * (n + 1), [0] * (n + 1), [0] * (n + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minimum, used = [math.inf] * (n + 1), [False] * (n + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], math.inf, 0
            for j in range(1, n + 1):
                if not used[j]:
                    current = costs[i0 - 1][j - 1] - u[i0] - v[j]
                    if current < minimum[j]:
                        minimum[j], way[j] = current, j0
                    if minimum[j] < delta:
                        delta, j1 = minimum[j], j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minimum[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            p[j0] = p[way[j0]]
            j0 = way[j0]
    result = [0] * n
    for j in range(1, n + 1):
        result[p[j] - 1] = j - 1
    return result


def composition_metadata(data, layers, sources, hashes):
    if data is None:
        return None
    if (type(data) is not dict or set(data) != {'schema_version', 'sources', 'slots'}
            or type(data['schema_version']) is not int or data['schema_version'] != 1
            or type(data['sources']) is not dict or set(data['sources']) != set(hashes)
            or type(data['slots']) is not dict or set(data['slots']) != {x['id'] for x in layers}):
        raise ValueError('COMPOSITION_SCHEMA')
    def tags(values):
        return (type(values) is list and len(values) <= 16
                and all(type(v) is str and re.fullmatch(r'[a-z][a-z0-9-]{0,31}', v) for v in values)
                and len(set(values)) == len(values))
    for source, digest in zip(sources, hashes):
        item = data['sources'][digest]
        if type(item) is not dict or set(item) != {'tags', 'protected_px'} or not tags(item['tags']):
            raise ValueError('COMPOSITION_SOURCE')
        regions = item['protected_px']
        sw, sh = source['oriented_px']
        if type(regions) is not list or len(regions) > 32:
            raise ValueError('COMPOSITION_REGION')
        for box in regions:
            if (type(box) is not list or len(box) != 4 or any(type(v) is not int for v in box)
                    or not (0 <= box[0] < box[2] <= sw and 0 <= box[1] < box[3] <= sh)):
                raise ValueError('COMPOSITION_REGION')
    for slot in data['slots'].values():
        if type(slot) is not dict or set(slot) != {'preferred_tags'} or not tags(slot['preferred_tags']):
            raise ValueError('COMPOSITION_SLOT')
    return data


def protected_cover_safe(size, slot, regions):
    """Compare protected boxes to the centered ImageOps.fit crop in pixel space."""
    sw, sh = size
    pw, ph = slot
    if sw * ph > sh * pw:
        # Crop width = sh * pw / ph, centered horizontally.
        margin = sw * ph - sh * pw
        return all(2 * ph * l >= margin and 2 * ph * r <= 2 * sw * ph - margin
                   for l, t, r, b in regions)
    margin = sh * pw - sw * ph
    return all(2 * pw * t >= margin and 2 * pw * b <= 2 * sh * pw - margin
               for l, t, r, b in regions)


def plan(template, sources, names, *, dpi=300, fit='contain', allow_crop=False, composition=None):
    templates.validate(template)
    if type(dpi) is not int or not 72 <= dpi <= 1200 or fit not in ('contain', 'cover'):
        raise ValueError('LAYOUT_OPTIONS')
    if fit == 'cover' and allow_crop is not True:
        raise ValueError('CROP_CONSENT_REQUIRED')
    layers = sorted(template['layers'], key=lambda x: x['z'])
    if any(x['kind'] != 'photo' or x.get('rotation_deg', 0) != 0 or 'mask' in x for x in layers):
        raise ValueError('UNSUPPORTED_TEMPLATE_LAYERS')
    n = len(layers)
    if len(sources) != n or len(names) != n or any(not isinstance(x, str) or not x for x in names) or len(set(names)) != n:
        raise ValueError('SOURCE_COUNT_OR_NAMES')
    if any(not isinstance(s, dict) for s in sources):
        raise ValueError('SOURCE_METADATA')
    hashes = [s.get('sha256') for s in sources]
    if any(not isinstance(h, str) or not re.fullmatch(r'[0-9a-f]{64}', h) for h in hashes) or len(set(hashes)) != n:
        raise ValueError('SOURCE_HASHES')
    for source in sources:
        size = source.get('oriented_px')
        if (not isinstance(size, (list, tuple)) or len(size) != 2 or
                any(type(v) is not int or v <= 0 for v in size) or size[0] * size[1] > 100_000_000):
            raise ValueError('SOURCE_DIMENSIONS')
    composition = composition_metadata(composition, layers, sources, hashes)
    width, height = template['trim_mm']
    pixel = lambda mm: round(mm / 25.4 * dpi)
    pixel_width, pixel_height = pixel(width), pixel(height)
    pixel_rects = []
    for i, layer in enumerate(layers):
        x, y, w, h = layer['rect_mm']
        if x < 0 or y < 0 or x + w > width or y + h > height:
            raise ValueError('SLOT_OUTSIDE_TRIM')
        if any(bounds_overlap(layer, other) for other in layers[:i]):
            raise ValueError('SLOT_OVERLAP')
        px, py, pw, ph = map(pixel, (x, y, w, h))
        if pw <= 0 or ph <= 0 or px + pw > pixel_width or py + ph > pixel_height:
            raise ValueError('SLOT_PIXEL_BOUNDS')
        if any(px < ax + aw and ax < px + pw and py < ay + ah and ay < py + ph
               for ax, ay, aw, ah in pixel_rects):
            raise ValueError('SLOT_PIXEL_OVERLAP')
        pixel_rects.append((px, py, pw, ph))

    metrics, costs, choices = [], [], []
    for i, layer in enumerate(layers):
        _, _, w, h = layer['rect_mm']
        row, cost, row_choices = [], [], []
        for j, source in enumerate(sources):
            sw, sh = source['oriented_px']
            actual_fit, fallback, match = fit, False, None
            if composition is not None:
                declared = composition['sources'][hashes[j]]
                preferred = composition['slots'][layer['id']]['preferred_tags']
                match = bool(set(preferred) & set(declared['tags'])) if preferred else None
                if fit == 'cover' and not protected_cover_safe(
                        (sw, sh), pixel_rects[i][2:], declared['protected_px']):
                    actual_fit, fallback = 'contain', True
            full_scale = (min if actual_fit == 'contain' else max)(w / sw, h / sh)
            # The renderer's contain mode uses thumbnail and never upscales.
            scale = min(full_scale, 25.4 / dpi) if actual_fit == 'contain' else full_scale
            effective = 25.4 / scale
            ratio = (sw / sh) / (w / h)
            fraction = (sw * scale * sh * scale / (w * h) if actual_fit == 'contain'
                        else min(ratio, 1 / ratio))
            full_dpi = 25.4 / full_scale
            low = full_dpi < dpi
            row.append((effective, full_dpi, min(1.0, fraction), low))
            # One extra low-DPI assignment outweighs all aspect penalties.
            base_cost = int(low) * (n * 1_000_000 + 1) + round((1 - fraction) * 1_000_000)
            if composition is not None:
                base_max = (n * 1_000_000 + 1) + 1_000_000
                tag_weight = n * base_max + 1
                fallback_weight = n * (tag_weight + base_max) + 1
                base_cost += int(match is False) * tag_weight + int(fallback) * fallback_weight
            cost.append(base_cost)
            row_choices.append((actual_fit, fallback, match))
        metrics.append(row)
        costs.append(cost)
        choices.append(row_choices)
    assignment = minimum_assignment(costs)
    frames, checks, warnings = [], [], set()
    if fit == 'cover':
        warnings.add('CROP_VISUAL_REVIEW')
    for i, j in enumerate(assignment):
        effective, full_dpi, fraction, low = metrics[i][j]
        actual_fit, fallback, match = choices[i][j]
        if low:
            warnings.add('LOW_DPI')
        if fallback:
            warnings.add('PROTECTED_CROP_FALLBACK')
        frames.append({'image': names[j], 'rect_mm': layers[i]['rect_mm'], 'fit': actual_fit})
        checks.append({'slot_id': layers[i]['id'], 'source_index': j + 1, 'sha256': hashes[j],
                       'effective_dpi': round(effective, 2), 'full_slot_dpi': round(full_dpi, 2),
                       'area_fraction': round(fraction, 6)})
        if composition is not None:
            checks[-1]['composition'] = {'preference_match': match, 'crop_fallback': fallback,
                                         'protected_count': len(composition['sources'][hashes[j]]['protected_px'])}
    method = 'MIN_COST_DECLARED_COMPOSITION' if composition is not None else 'MIN_COST_ASPECT_AND_DPI'
    return {'schema_version': 1, 'status': 'REVIEW_REQUIRED', 'method': method,
            'layout': {'size_mm': list(template['trim_mm']), 'dpi': dpi, 'frames': frames},
            'assignments': checks, 'warnings': sorted(warnings), 'visual_qa': 'NOT_VERIFIED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--template', type=Path, required=True)
    parser.add_argument('--dpi', type=int, default=300)
    parser.add_argument('--fit', choices=('contain', 'cover'), default='contain')
    parser.add_argument('--allow-crop', action='store_true')
    parser.add_argument('--composition', type=Path,
                        help='Optional explicit source tags, protected rectangles and slot preferences')
    parser.add_argument('photos', nargs='+', type=Path)
    args = parser.parse_args()
    try:
        with args.template.open('rb') as stream:
            template = templates.load(stream.read(templates.MAX_BYTES + 1))
        templates.validate(template)
        if not 2 <= len(args.photos) <= 20 or len(args.photos) != sum(
                layer['kind'] == 'photo' for layer in template['layers']):
            raise ValueError('SOURCE_COUNT')
        inventory = inspect_sources(args.photos, expected_count=None)
        if inventory['status'] != 'PASS':
            raise ValueError('SOURCE_INVENTORY_REVIEW')
        composition = None
        if args.composition is not None:
            with args.composition.open('rb') as stream:
                composition = templates.load(stream.read(templates.MAX_BYTES + 1))
            if type(composition) is not dict:
                raise ValueError('COMPOSITION_SCHEMA')
        result = plan(template, inventory['sources'], [str(p) for p in args.photos],
                      dpi=args.dpi, fit=args.fit, allow_crop=args.allow_crop, composition=composition)
    except (OSError, ValueError, UnicodeError, ImportError, RecursionError):
        print('LAYOUT_INPUT_INVALID_OR_PILLOW_UNAVAILABLE', file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
