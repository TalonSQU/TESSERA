import unittest
from tools.publication_crop import simulate

class CropTests(unittest.TestCase):
    def test_story(self):
        r=simulate(1600,900,9,16,[(600,100,900,800),(0,0,100,100)])
        self.assertEqual(r['crop'],[547,0,1053,900])
        self.assertEqual(r['clipped_ordinals'],[1])
    def test_feed(self):
        self.assertEqual(simulate(900,1600,1,1,[])['crop'],[0,350,900,1250])
    def test_invalid(self):
        for args in [(True,1,1,1,[]),(1,100,100,1,[]),(10,10,1,1,[(0,0,11,1)])]:
            with self.assertRaises(ValueError):
                simulate(*args)
