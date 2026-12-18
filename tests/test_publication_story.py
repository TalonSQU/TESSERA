import unittest
from datetime import date
from tools.publication_preflight import validate_telegram_story_photo

class StoryPhotoTests(unittest.TestCase):
    def test_boundaries(self):
        today = date(2026, 12, 18)
        for w,h,n,expected in [(1080,1920,9999999,"DECLARED_LIMITS_PASS"),(1080,1920,10000000,"DECLARED_LIMITS_PASS"),(1080,1920,10000001,"FAIL"),(1079,1920,1,"FAIL"),(1920,1080,1,"FAIL"),(1080,1920,True,"FAIL")]:
            with self.subTest(w=w,h=h,n=n):
                r=validate_telegram_story_photo(dict(width=w,height=h,bytes=n),today)
                self.assertEqual(r["rules"],expected)
                self.assertEqual(r["publication"],"NOT_RUN")
                self.assertEqual(r["permissions"],"NOT_VERIFIED")
    def test_stale(self):
        self.assertEqual(validate_telegram_story_photo({},date(2027,1,18))["rules"],"STALE")
