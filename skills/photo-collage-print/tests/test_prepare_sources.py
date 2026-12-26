import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import prepare_sources

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipIf(Image is None, 'Pillow is optional')
class PrepareSourcesTests(unittest.TestCase):
    def sources(self, root):
        paths = []
        for i in range(2):
            path = root / f'private-name-{i}.png'
            Image.new('RGB', (40, 60), (i * 100, 30, 50)).save(path)
            paths.append(path)
        return paths

    def test_snapshot_preserves_bytes_and_omits_original_names(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = self.sources(root)
            hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
            result = prepare_sources.prepare(paths, root / 'snapshot', 2)
            self.assertEqual(result['status'], 'COMPLETE')
            manifest = (root / 'snapshot' / 'manifest.json').read_text(encoding='utf-8')
            self.assertNotIn('private-name', manifest)
            for row, digest, path in zip(result['sources'], hashes, paths):
                self.assertEqual(row['sha256'], digest)
                self.assertEqual(hashlib.sha256((root / 'snapshot' / row['file']).read_bytes()).hexdigest(), digest)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
            with self.assertRaises(FileExistsError):
                prepare_sources.prepare(paths, root / 'snapshot', 2)

    def test_wrong_count_and_duplicates_do_not_create_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = self.sources(root)
            for values, expected in ((paths, 3), ([paths[0], paths[0]], 2)):
                with self.assertRaises(ValueError):
                    prepare_sources.prepare(values, root / 'snapshot', expected)
                self.assertFalse((root / 'snapshot').exists())

    def test_corrupt_source_does_not_create_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = self.sources(root)
            paths[1].write_bytes(b'corrupt')
            with self.assertRaises(ValueError):
                prepare_sources.prepare(paths, root / 'snapshot', 2)
            self.assertFalse((root / 'snapshot').exists())

    def test_verify_detects_tampering_and_extra_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = root / 'snapshot'
            result = prepare_sources.prepare(self.sources(root), snapshot, 2)
            self.assertEqual(prepare_sources.verify(snapshot)['status'], 'PASS')
            extra = snapshot / 'unexpected.txt'
            extra.write_text('unrelated', encoding='utf-8')
            self.assertEqual(prepare_sources.verify(snapshot)['status'], 'REVIEW')
            extra.unlink()
            (snapshot / result['sources'][0]['file']).write_bytes(b'changed')
            self.assertEqual(prepare_sources.verify(snapshot)['status'], 'REVIEW')

    def test_source_change_after_inventory_leaves_review_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = self.sources(root)
            inventory = prepare_sources.inspect_sources

            def change_source(*args, **kwargs):
                result = inventory(*args, **kwargs)
                paths[0].write_bytes(b'changed')
                return result

            with mock.patch.object(prepare_sources, 'inspect_sources', side_effect=change_source):
                self.assertEqual(prepare_sources.prepare(paths, root / 'snapshot', 2)['status'], 'REVIEW')
            self.assertEqual(prepare_sources.verify(root / 'snapshot')['status'], 'REVIEW')

    def test_changed_snapshot_before_completion_is_not_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            save = prepare_sources.save_manifest

            def change_copy(destination, manifest, overwrite):
                save(destination, manifest, overwrite)
                if manifest['status'] == 'RUNNING' and len(manifest['sources']) == 1:
                    (destination / manifest['sources'][0]['file']).write_bytes(b'changed')

            with mock.patch.object(prepare_sources, 'save_manifest', side_effect=change_copy):
                result = prepare_sources.prepare(self.sources(root), root / 'snapshot', 2)
            self.assertEqual(result['status'], 'REVIEW')

    def test_verify_rejects_forged_image_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = root / 'snapshot'
            prepare_sources.prepare(self.sources(root), snapshot, 2)
            path = snapshot / 'manifest.json'
            manifest = json.loads(path.read_text(encoding='utf-8'))
            manifest['sources'][0]['oriented_px'] = [999, 999]
            path.write_text(json.dumps(manifest), encoding='utf-8')
            self.assertEqual(prepare_sources.verify(snapshot)['status'], 'REVIEW')
