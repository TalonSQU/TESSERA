import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import batch_export as batch

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'Pillow is optional')
class BatchExportTests(unittest.TestCase):
    def fixture(self, root):
        for i in range(2):
            Image.new('RGB', (300, 450), (i * 100, 20, 40)).save(root / f'{i}.png')
        layout = {'size_mm': [100, 100], 'dpi': 72, 'frames': [
            {'image': '0.png', 'rect_mm': [5, 5, 40, 90]},
            {'image': '1.png', 'rect_mm': [55, 5, 40, 90]}]}
        (root / 'layout.json').write_text(json.dumps(layout), encoding='utf-8')
        plan = {'schema_version': 1, 'jobs': [{'id': 'first', 'layout': 'layout.json', 'format': 'png'}]}
        (root / 'batch.json').write_text(json.dumps(plan), encoding='utf-8')
        return root / 'batch.json'

    def test_build_and_restore_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            plan = self.fixture(root)
            result = batch.build(plan, root / 'v1')
            self.assertEqual(result['status'], 'COMPLETE')
            batch.restore(root / 'v1', root / 'restored')
            self.assertEqual((root / 'v1' / 'first.png').read_bytes(), (root / 'restored' / 'first.png').read_bytes())
            with self.assertRaises(FileExistsError):
                batch.build(plan, root / 'v1')
            with self.assertRaises(FileExistsError):
                batch.restore(root / 'v1', root / 'restored')

    def test_tampered_snapshot_is_not_restored(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            batch.build(self.fixture(root), root / 'v1')
            (root / 'v1' / 'first.png').write_bytes(b'tampered')
            with self.assertRaises(ValueError):
                batch.restore(root / 'v1', root / 'restored')
            self.assertFalse((root / 'restored').exists())

    def test_failed_job_preserves_partial_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            plan = self.fixture(root)
            value = json.loads(plan.read_text(encoding='utf-8'))
            value['jobs'].append({'id': 'missing', 'layout': 'missing.json', 'format': 'png'})
            plan.write_text(json.dumps(value), encoding='utf-8')
            result = batch.build(plan, root / 'partial')
            self.assertEqual(result['status'], 'REVIEW')
            self.assertTrue((root / 'partial' / 'first.png').is_file())
            with self.assertRaises(ValueError):
                batch.restore(root / 'partial', root / 'restored')

    def test_crop_requires_consent_and_formats_verify(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            plan = self.fixture(root)
            layout = json.loads((root / 'layout.json').read_text(encoding='utf-8'))
            layout['frames'][0]['fit'] = 'cover'
            (root / 'layout.json').write_text(json.dumps(layout), encoding='utf-8')
            self.assertEqual(batch.build(plan, root / 'no-crop')['status'], 'REVIEW')
            value = json.loads(plan.read_text(encoding='utf-8'))
            value['jobs'] = [{'id': f'item-{fmt}', 'layout': 'layout.json', 'format': fmt}
                             for fmt in ('png', 'jpg', 'tiff')]
            plan.write_text(json.dumps(value), encoding='utf-8')
            self.assertEqual(batch.build(plan, root / 'approved', allow_crop=True)['status'], 'COMPLETE')

    def test_manifest_cannot_escape_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            batch.build(self.fixture(root), root / 'v1')
            manifest = root / 'v1' / 'manifest.json'
            value = json.loads(manifest.read_text(encoding='utf-8'))
            value['jobs'][0]['id'] = '../escape'
            manifest.write_text(json.dumps(value), encoding='utf-8')
            with self.assertRaises(ValueError):
                batch.restore(root / 'v1', root / 'restored')
            self.assertFalse((root / 'restored').exists())

    def test_batch_rejects_sources_outside_layout_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            work = root / 'work'
            work.mkdir()
            plan = self.fixture(work)
            (root / 'outside.png').write_bytes((work / '0.png').read_bytes())
            layout = json.loads((work / 'layout.json').read_text(encoding='utf-8'))
            for index, name in enumerate(('../outside.png', str(root / 'outside.png'))):
                layout['frames'][0]['image'] = name
                (work / 'layout.json').write_text(json.dumps(layout), encoding='utf-8')
                self.assertEqual(batch.build(plan, root / f'result-{index}')['status'], 'REVIEW')

    def test_changed_output_after_verification_cannot_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            plan = self.fixture(root)
            verify = batch.verifier.verify

            def change_output(*args, **kwargs):
                result = verify(*args, **kwargs)
                args[3].write_bytes(b'changed after verification')
                return result

            with mock.patch.object(batch.verifier, 'verify', side_effect=change_output):
                self.assertEqual(batch.build(plan, root / 'result')['status'], 'REVIEW')

    def test_changed_source_after_preflight_cannot_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            plan = self.fixture(root)
            compose = batch.collage.compose

            def change_source(*args, **kwargs):
                Image.new('RGB', (300, 450), (20, 40, 80)).save(root / '0.png')
                return compose(*args, **kwargs)

            with mock.patch.object(batch.collage, 'compose', side_effect=change_source):
                self.assertEqual(batch.build(plan, root / 'result')['status'], 'REVIEW')

    def test_report_size_limit_applies_before_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            batch.build(self.fixture(root), root / 'v1')
            report = root / 'v1' / 'first.report.json'
            report.write_bytes(b' ' * (batch.templates.MAX_BYTES + 1))
            import hashlib
            manifest = root / 'v1' / 'manifest.json'
            value = json.loads(manifest.read_text(encoding='utf-8'))
            value['jobs'][0]['artifacts'][report.name] = hashlib.sha256(report.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(value), encoding='utf-8')
            with self.assertRaises(ValueError):
                batch.restore(root / 'v1', root / 'restored')
            self.assertFalse((root / 'restored').exists())

    def test_open_rejects_replaced_file_before_reading(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            source, replacement = root / 'source', root / 'replacement'
            source.write_bytes(b'expected')
            replacement.write_bytes(b'unrelated private content')
            original_open = batch.os.open

            def swap(path, flags):
                source.unlink()
                replacement.rename(source)
                return original_open(path, flags)

            with mock.patch.object(batch.os, 'open', side_effect=swap):
                with self.assertRaises(ValueError):
                    with batch.open_regular(source):
                        self.fail('replaced file was opened')
