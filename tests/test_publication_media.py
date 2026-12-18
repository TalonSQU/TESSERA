import struct
import unittest
import zlib
from tools.publication_media import inspect_png

def chunk(kind, payload):
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind+payload)&0xffffffff)

def png(w=1, h=1, extra=b""):
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0)) + extra + chunk(b"IDAT",zlib.compress(b"\0\xff\0\0")) + chunk(b"IEND",b"")

class MediaTests(unittest.TestCase):
    def test_valid(self):
        r=inspect_png(png())
        self.assertEqual((r["width"],r["height"],r["png_structure"]),(1,1,"PASS"))
        self.assertEqual(r["visual_review"],"NOT_VERIFIED")
    def test_invalid(self):
        for data in (png()[:-1],png(4097),png(extra=chunk(b"tEXt",b"x\0y")),png(2,2)):
            with self.subTest(data=data), self.assertRaises(ValueError):
                inspect_png(data)
