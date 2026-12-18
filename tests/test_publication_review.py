import unittest
from datetime import date
import struct
import zlib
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

    def test_png_crop_binding(self):
        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
        png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(b"\0\xff\0\0")) + chunk(b"IEND", b""))
        args=(("s","telegram","channel","public"),[],[],"text",date(2026,12,18))
        r=review(*args,png_bytes=png,crop=(1,1,1,1,[]))
        self.assertEqual(r["media"]["png_structure"],"PASS")
        self.assertEqual(r["rules"]["file_verified"],"NOT_VERIFIED")
        self.assertEqual(r["rules"]["rules"],"DECLARED_LIMITS_PASS")
        self.assertEqual(r["publication"],"NOT_RUN")
        with self.assertRaises(ValueError):
            review(*args,png_bytes=png,crop=(2,1,1,1,[]))
        with self.assertRaises(ValueError):
            review(*args,png_bytes=png,photo={"width":1,"height":1,"bytes":len(png)})
