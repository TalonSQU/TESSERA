import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
try:
    from PIL import Image, ImageCms
except ImportError:
    Image = None

import print_handoff as handoff


class AttestationTests(unittest.TestCase):
    def test_external_approval_is_bound_to_exact_manifest_bytes(self):
        raw = b'{"schema_version":1}\n'
        attestation = {'schema_version': 1, 'manifest_sha256': hashlib.sha256(raw).hexdigest(),
                       'visual_qa': 'APPROVED', 'print_qa': 'APPROVED',
                       'visual_evidence': 'review-17', 'print_evidence': 'proof-42'}
        result = handoff.attest(raw, attestation)
        self.assertEqual(result['approval_evidence'], 'USER_ATTESTED')
        self.assertEqual(result['handoff_status'], 'READY_FOR_HANDOFF')
        with self.assertRaisesRegex(ValueError, 'HANDOFF_ATTESTATION'):
            handoff.attest(raw + b' ', attestation)
        attestation['print_qa'] = 'NOT_VERIFIED'
        attestation['print_evidence'] = None
        self.assertEqual(handoff.attest(raw, attestation)['handoff_status'], 'NOT_VERIFIED')
        self.assertEqual(handoff.attest(raw)['approval_evidence'], 'NOT_VERIFIED')
        attestation['visual_qa'] = 'REJECTED'
        self.assertEqual(handoff.attest(raw, attestation)['handoff_status'], 'BLOCKED')
        attestation['visual_evidence'] = None
        with self.assertRaisesRegex(ValueError, 'HANDOFF_ATTESTATION'):
            handoff.attest(raw, attestation)


@unittest.skipIf(Image is None or not os.environ.get('TESSERA_TEST_CMYK_ICC'),
                 'real CMYK printer ICC not supplied')
class HandoffImageTests(unittest.TestCase):
    def test_rechecks_conversion_and_rejects_changed_artifacts(self):
        import export_cmyk_tiff
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rgb, cmyk, report = root / 'art.png', root / 'print.tiff', root / 'conversion.json'
            profile = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
            with Image.new('RGB', (40, 60), (30, 80, 120)) as image:
                image.save(rgb, dpi=(300, 300), icc_profile=profile)
            result = export_cmyk_tiff.export(rgb, Path(os.environ['TESSERA_TEST_CMYK_ICC']), cmyk)
            report.write_bytes(handoff.canonical(result))
            manifest = handoff.inspect(rgb, cmyk, report)
            self.assertEqual(manifest['technical_status'], 'PASS')
            self.assertEqual(manifest['print_qa'], 'NOT_VERIFIED')
            self.assertEqual(manifest['rgb_sha256'], hashlib.sha256(rgb.read_bytes()).hexdigest())
            manifest_path, approval = root / 'manifest.json', root / 'approval.json'
            raw = handoff.canonical(manifest)
            manifest_path.write_bytes(raw)
            self.assertEqual(handoff.verify(rgb, cmyk, report, manifest_path)['handoff_status'], 'NOT_VERIFIED')
            approval.write_bytes(handoff.canonical({
                'schema_version': 1, 'manifest_sha256': hashlib.sha256(raw).hexdigest(),
                'visual_qa': 'APPROVED', 'print_qa': 'APPROVED',
                'visual_evidence': 'review-17', 'print_evidence': 'proof-42'}))
            self.assertEqual(handoff.verify(rgb, cmyk, report, manifest_path, approval)['handoff_status'],
                             'READY_FOR_HANDOFF')
            manifest_path.write_bytes(raw + b' ')
            with self.assertRaisesRegex(ValueError, 'HANDOFF_ATTESTATION'):
                handoff.verify(rgb, cmyk, report, manifest_path, approval)
            manifest_path.write_bytes(raw)
            report.write_bytes(handoff.canonical(dict(result, output_sha256='0' * 64)))
            with self.assertRaisesRegex(ValueError, 'HANDOFF_CONVERSION'):
                handoff.inspect(rgb, cmyk, report)
