#!/usr/bin/env python3
"""Prepare a private visual review of a verified single-photo edit."""
import argparse
import io
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills' / 'real-asset-composer' / 'scripts'))
import edit_photo as editor


def prepare(source, policy, recipe, edit_dir, destination, policy_sha256):
    from PIL import Image, ImageDraw

    editor.verify(source, policy, recipe, edit_dir, policy_sha256=policy_sha256)
    original = editor.read_file(source, editor.MAX_BYTES)
    result = editor.read_file(Path(edit_dir) / 'edited.png', editor.MAX_BYTES)
    receipt = editor.parse_json(editor.read_file(Path(edit_dir) / 'receipt.json', editor.MAX_JSON))
    if (receipt['source_sha256'] != editor.sha(original) or
            receipt['output_sha256'] != editor.sha(result) or
            receipt['policy_sha256'] != policy_sha256 or
            receipt['recipe_sha256'] != editor.sha(editor.canonical(recipe))):
        raise ValueError('REVIEW_INPUT_CHANGED')
    source_image, _ = editor.decode(original)
    with Image.open(io.BytesIO(result), formats=('PNG',)) as image:
        result_image = image.convert('RGB')
    canvas = Image.new('RGB', (1200, 650), '#202020')
    draw = ImageDraw.Draw(canvas)
    for index, (label, image) in enumerate((('SOURCE', source_image), ('EDITED', result_image))):
        image.thumbnail((580, 600), Image.Resampling.LANCZOS)
        x = index * 600 + (600 - image.width) // 2
        canvas.paste(image, (x, 35 + (600 - image.height) // 2))
        draw.text((index * 600 + 12, 10), label, fill='white')
    buffer = io.BytesIO()
    canvas.save(buffer, format='PNG')
    preview = buffer.getvalue()
    report = {
        'schema_version': 1, 'technical_check': 'PASS', 'visual_qa': 'NOT_VERIFIED',
        'source_sha256': editor.sha(original), 'output_sha256': editor.sha(result),
        'policy_sha256': policy_sha256, 'recipe_sha256': editor.sha(editor.canonical(recipe)),
        'preview_sha256': editor.sha(preview),
        'preview_limitations': ['THUMBNAIL', 'NO_COLOR_PROOF'],
        'review_questions': ['Is the framing acceptable?', 'Are important details visible?',
                             'Is the result suitable for the intended use?'],
    }
    destination = Path(destination)
    editor.no_links(destination.parent, directory=True)
    destination.mkdir(mode=0o700, exist_ok=False)
    for name, data in (('comparison.png', preview), ('review.json', editor.canonical(report) + b'\n')):
        with (destination / name).open('xb') as stream:
            stream.write(data)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'policy', 'recipe', 'edit-dir', 'destination'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--policy-sha256', required=True)
    args = parser.parse_args()
    try:
        policy = editor.parse_json(editor.read_file(args.policy, editor.MAX_JSON))
        recipe = editor.parse_json(editor.read_file(args.recipe, editor.MAX_JSON))
        report = prepare(args.source, policy, recipe, args.edit_dir, args.destination, args.policy_sha256)
        print(json.dumps(report, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, TypeError, ImportError):
        print('BLOCKED: REVIEW_INPUT_OR_OUTPUT', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
