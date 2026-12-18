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
