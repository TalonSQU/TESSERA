import hashlib
import io
import os
from pathlib import Path
import sys
import tempfile
import subprocess
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import pdf_geometry as geometry


def info(trim='7.20 7.20 79.20 151.20', bleed='0.00 0.00 86.40 158.40', rotation=0):
    return (f'Pages: 1\nEncrypted: no\nPage    1 rot: {rotation}\n'
            'Page    1 MediaBox: 0.00 0.00 86.40 158.40\n'
            'Page    1 CropBox: 0.00 0.00 86.40 158.40\n'
            f'Page    1 BleedBox: {bleed}\nPage    1 TrimBox: {trim}\n').encode('ascii')


def synthetic_pdf(second_boxes=True):
    boxes = b' /TrimBox [7.2 7.2 79.2 151.2] /BleedBox [0 0 86.4 158.4]'
    page = b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 86.4 158.4] /Contents 5 0 R'
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
               b'<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>',
               page + boxes + b' >>', page + (boxes if second_boxes else b'') + b' >>',
               b'<< /Length 4 >>\nstream\nq Q\nendstream']
    raw, offsets = bytearray(b'%PDF-1.4\n'), [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(raw))
        raw.extend(str(index).encode() + b' 0 obj\n' + obj + b'\nendobj\n')
    xref = len(raw)
    raw.extend(b'xref\n0 6\n0000000000 65535 f \n')
    for offset in offsets[1:]:
        raw.extend(('%010d 00000 n \n' % offset).encode())
    raw.extend(b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n' + str(xref).encode() + b'\n%%EOF\n')
    return bytes(raw)


class PdfGeometryTests(unittest.TestCase):
    def test_tool_timeout_and_excess_output_block(self):
        for timeout in (True, False):
            with self.subTest(timeout=timeout):
                process = mock.Mock()
                process.stdin = io.BytesIO()
                process.stdout = io.BytesIO(b'x' * (geometry.MAX_TOOL_OUTPUT + 1))
                process.stderr = io.BytesIO()
                process.returncode = 0
                process.wait.side_effect = ([subprocess.TimeoutExpired('pdfinfo', 20), 0] if timeout else [0])
                with mock.patch.object(geometry.subprocess, 'Popen', return_value=process) as start:
                    with self.assertRaisesRegex(ValueError, 'PDF_TOOL_TIMEOUT' if timeout else 'PDF_TOOL_FAILED'):
                        geometry.run_pdfinfo(Path(sys.executable), b'%PDF-fixture', geometry.MAX_PAGES)
                self.assertFalse(start.call_args.kwargs['shell'])
                self.assertEqual(start.call_args.args[0][-1], '-')

    def test_effective_boxes_are_checked_without_claiming_pdf_conformance(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'art.pdf'
            path.write_bytes(b'%PDF-fixture')
            with mock.patch.object(geometry, 'run_pdfinfo', return_value=info()) as run:
                result = geometry.check_pdf(path, Path(directory) / 'pdfinfo.exe',
                                            trim_mm=(25.4, 50.8), bleed_mm=2.54)
            self.assertEqual(result['status'], 'EFFECTIVE_GEOMETRY_PASS')
            self.assertEqual(result['sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
            for field in ('explicit_boxes', 'pdf_x', 'icc', 'bleed_content', 'print_qa'):
                self.assertEqual(result[field], 'NOT_VERIFIED')
            self.assertEqual(run.call_args.args[1], b'%PDF-fixture')

    def test_rejects_default_boxes_rotation_and_oversize_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'art.pdf'
            path.write_bytes(b'%PDF-fixture')
            for response in (info(trim='0 0 86.4 158.4'), info(rotation=90)):
                with self.subTest(response=response), mock.patch.object(geometry, 'run_pdfinfo', return_value=response):
                    with self.assertRaises(ValueError):
                        geometry.check_pdf(path, Path(directory) / 'pdfinfo.exe', trim_mm=(25.4, 50.8), bleed_mm=2.54)
            with mock.patch.object(geometry, 'MAX_PDF_BYTES', 4), mock.patch.object(geometry, 'run_pdfinfo') as run:
                with self.assertRaises(ValueError):
                    geometry.check_pdf(path, Path(directory) / 'pdfinfo.exe', trim_mm=(25.4, 50.8), bleed_mm=2.54)
                run.assert_not_called()

    @unittest.skipUnless(os.environ.get('TESSERA_TEST_PDFINFO'), 'Poppler pdfinfo not supplied')
    def test_real_poppler_checks_every_page_and_rejects_default_boxes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'art.pdf'
            executable = Path(os.environ['TESSERA_TEST_PDFINFO'])
            path.write_bytes(synthetic_pdf())
            result = geometry.check_pdf(path, executable, trim_mm=(25.4, 50.8), bleed_mm=2.54)
            self.assertEqual(len(result['pages']), 2)
            path.write_bytes(synthetic_pdf(second_boxes=False))
            with self.assertRaisesRegex(ValueError, 'PDF_GEOMETRY_MISMATCH'):
                geometry.check_pdf(path, executable, trim_mm=(25.4, 50.8), bleed_mm=2.54)

