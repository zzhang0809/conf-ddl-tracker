import unittest
from tracker import extract, normalize, compare
class Tests(unittest.TestCase):
 def setUp(self): self.c={'url':'https://example.org','track':'main','timezone':'AoE'}
 def test_extension(self):
  a=extract('<p>Paper submission: January 10, 2027</p>',self.c)['paper']; b=extract('<p>Paper submission: <del>January 10, 2027</del> January 20, 2027</p>',self.c)['paper']; self.assertEqual(compare(a,b),'extended')
 def test_aoe(self): self.assertEqual(normalize('2027-01-10','AoE'),'2027-01-11T11:59:00+00:00')
 def test_workshop(self): self.assertEqual(extract('<p>Workshop paper submission: January 10, 2027</p>',self.c),{})
 def test_ambiguous(self): self.assertEqual(extract('<p>Paper submission: January 10, 2027 or January 20, 2027</p>',self.c),{})
 def test_unchanged(self):
  a=extract('<p>Paper submission: January 10, 2027</p>',self.c)['paper']; self.assertIsNone(compare(a,a))
 def test_four(self): self.assertEqual(len(extract('<p>Abstract registration: January 1, 2027</p><p>Paper submission: January 2, 2027</p><p>Notification: March 1, 2027</p><p>Camera-ready: April 1, 2027</p>',self.c)),4)
