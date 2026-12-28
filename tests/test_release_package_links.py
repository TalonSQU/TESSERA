"""Verify navigation in the actual catalog ZIP, not the larger checkout."""
import io
import pathlib
import sys
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_catalog_package import package_bytes
from catalog_package_policy import COMMERCIAL_EXAMPLE, allowed_member
from check_release_inventory import relative_links


class ReleasePackageLinksTests(unittest.TestCase):
    def test_commercial_example_has_exact_versioned_allowlist(self):
        self.assertFalse(allowed_member(COMMERCIAL_EXAMPLE, "0.2.31"))
        self.assertTrue(allowed_member(COMMERCIAL_EXAMPLE, "0.2.32"))
        self.assertFalse(allowed_member("skills/commercial-readiness/examples/other.json", "0.2.32"))
        self.assertFalse(allowed_member("skills/commercial-readiness/examples/../other.json", "0.2.32"))

    def test_packaged_markdown_links_resolve(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        prefix = "TESSERA-" + version + "/"
        with zipfile.ZipFile(io.BytesIO(package_bytes(ROOT, version, "a" * 40))) as archive:
            names = {name.removeprefix(prefix) for name in archive.namelist()}
            dirs = {str(parent) for name in names for parent in pathlib.PurePosixPath(name).parents}
            docs = sorted(name for name in names if name.endswith(".md"))
            self.assertTrue(docs)
            for name in docs:
                with self.subTest(path=name):
                    text = archive.read(prefix + name).decode("utf-8")
                    self.assertEqual(relative_links(name, text, names | dirs), [])
