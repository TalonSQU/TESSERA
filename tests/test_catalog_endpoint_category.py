import unittest
from tools.catalog_index import endpoint_category

class EndpointCategoryTests(unittest.TestCase):
    def test_fixed_labels(self):
        for path, expected in [("", "REPOSITORY"), ("git/ref/tags/private", "REF"), ("git/matching-refs/tags/v", "MATCHING_REFS"), ("git/tags/abc", "TAG"), ("git/commits/abc", "COMMIT"), ("git/trees/abc", "TREE"), ("git/blobs/abc", "BLOB"), ("compare/abc", "COMPARE"), ("releases/latest", "RELEASE"), ("secret", "UNKNOWN")]:
            with self.subTest(expected=expected):
                self.assertEqual(endpoint_category(path), expected)
