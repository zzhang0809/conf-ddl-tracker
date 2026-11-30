import unittest
from tracker_v2 import validate
class V2(unittest.TestCase):
 def setUp(self):
  self.c={'name':'Test 2027','track':'main','timezone':'AoE'}
  self.text='Test 2027 Winter Paper submission January 10, 2027 Summer Paper submission June 10, 2027'
  self.r={'edition_evidence':'Test 2027','items':[{'kind':'paper','cycle':'winter','cycle_evidence':'Winter','date':'2027-01-10','evidence':'Paper submission January 10, 2027'},{'kind':'paper','cycle':'summer','cycle_evidence':'Summer','date':'2027-06-10','evidence':'Paper submission June 10, 2027'}]}
 def test_cycles(self): self.assertEqual(len(validate(self.r,self.text,self.c,'https://example.org')),2)
 def test_wrong_edition(self):
  self.r['edition_evidence']='Test 2026'
  with self.assertRaises(ValueError): validate(self.r,self.text,self.c,'https://example.org')
 def test_hallucination(self):
  self.r['items'][0]['date']='2027-01-11'
  self.assertNotIn('winter|paper',validate(self.r,self.text,self.c,'https://example.org'))
