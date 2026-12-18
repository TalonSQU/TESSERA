import unittest
from datetime import date
from tools.publication_preflight import validate, CHECKED

class PublicationPreflightTests(unittest.TestCase):
    def test_text(self):
        for n in (0, 4095, 4096, 4097):
            self.assertEqual(validate("telegram","sendMessage","я"*n,CHECKED)["rules"], "DECLARED_LIMITS_PASS" if 0<n<=4096 else "FAIL")
    def test_photo(self):
        for n in (1023,1024,1025):
            self.assertEqual(validate("telegram","sendPhoto_multipart","x"*n,CHECKED,{"width":5000,"height":5000,"bytes":10000000})["rules"],"DECLARED_LIMITS_PASS" if n<=1024 else "FAIL")
    def test_bad_photo(self):
        for p in (None,{"width":True,"height":1,"bytes":1},{"width":21,"height":1,"bytes":1},{"width":5001,"height":5000,"bytes":1},{"width":1,"height":1,"bytes":10000001}):
            self.assertEqual(validate("telegram","sendPhoto_multipart","",CHECKED,p)["rules"],"FAIL")
    def test_unknown(self):
        self.assertEqual(validate("vk","wall","x",CHECKED)["rules"],"NOT_VERIFIED")
        self.assertEqual(validate("telegram","sendMessage","x",date(2027,2,1))["rules"],"STALE")
    def test_no_acceptance(self):
        r=validate("telegram","sendMessage","x",CHECKED)
        self.assertEqual((r["publication"],r["file_verified"],r["native_preview"]),("NOT_RUN","NOT_VERIFIED","NOT_VERIFIED"))

    def test_vk_wall(self):
        from tools.publication_preflight import validate_vk_wall
        for message, attachments, expected in (("", [], "FAIL"), ("text", [], "DECLARED_SCHEMA_PASS"), ("", ["photo1_2"], "DECLARED_SCHEMA_PASS"), ("", [True], "FAIL")):
            r = validate_vk_wall(message, attachments, CHECKED)
            self.assertEqual(r["rules"], expected)
            self.assertEqual(r["permissions"], "NOT_VERIFIED")
            self.assertEqual(r["publication"], "NOT_RUN")
