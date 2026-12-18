import unittest
from datetime import date
from tools.publication_review import review

class ReviewTests(unittest.TestCase):
    def test_isolation(self):
        a=("s","vk","wall","public")
        b=("s","telegram","channel","private")
        rows=[{"scope":b,"claim":"x","allow":True}]
        r=review(a,["x"],rows,"text",date(2026,12,18))
        self.assertEqual(r["privacy"]["declared_claim_permissions"],"FAIL")
        self.assertEqual(r["rules"]["rules"],"DECLARED_SCHEMA_PASS")
        self.assertEqual(r["handoff"],"NOT_VERIFIED")
        r=review(b,["x"],rows,"text",date(2026,12,18))
        self.assertEqual(r["privacy"]["declared_claim_permissions"],"PASS")
        self.assertEqual(r["publication"],"NOT_RUN")
    def test_unknown(self):
        r=review(("s","vk","story","public"),[],[],"text",date(2026,12,18))
        self.assertEqual(r["rules"]["rules"],"NOT_VERIFIED")

    def test_declared_crop_binding(self):
        scope=("s","telegram","channel","public")
        photo={"width":10,"height":20,"bytes":100}
        args=(scope,[],[],"text",date(2026,12,18))
        r=review(*args,photo=photo,crop=(10,20,1,1,[]))
        self.assertEqual(r["framing"]["crop"],[0,5,10,15])
        for crop in ((20,10,1,1,[]), (), 1):
            with self.subTest(crop=crop), self.assertRaises(ValueError):
                review(*args,photo=photo,crop=crop)
