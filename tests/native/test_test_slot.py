"""Synthetic progress is explicit, atomic, scoped, and persistent."""
import ctypes as c
import unittest
from tests.native.test_scoring import Scoring, lib, Card
lib.castle_test_prepare.argtypes=[c.c_void_p,c.c_uint32,c.c_uint32,c.c_int]
class TestSlot(Scoring):
 def test_prepare_final_checkpoint_and_real_clear(self):
  self.assertEqual(lib.castle_test_prepare(self.e,485601,4856044,0),0)
  self.reload()
  self.assertEqual(lib.castle_current(self.e,485601,4856044),4856044)
  self.assertEqual(lib.castle_unlocked(self.e,485601,4856044),1)
  self.assertEqual(lib.castle_cleared_floor(self.e,485601),99)
  self.assertEqual(self.score(4856043).trophies,0)
  self.assertEqual(self.begin(1,4856044,(Card(100,1),)),0)
  self.assertEqual(self.finish_score(20),0)
  self.assertEqual(lib.castle_cleared_floor(self.e,485601),100)
  self.assertEqual(self.score(4856044).trophies,7)
 def test_completed_preset_no_award_then_replay(self):
  self.assertEqual(lib.castle_test_prepare(self.e,485601,4856044,1),0)
  self.reload()
  self.assertEqual(lib.castle_current(self.e,485601,4856044),0)
  self.assertEqual(self.score(4856044).trophies,0)
  self.assertEqual(lib.castle_reset(self.e,485601,4856044),0)
  self.assertEqual(lib.castle_current(self.e,485601,4856044),4856037)
  self.assertEqual(lib.castle_cleared_floor(self.e,485601),100)
 def test_invalid_busy_failure_and_other_event_preserved(self):
  self.start_sparkly();self.finish_score(20)
  before=self.saved
  self.assertEqual(lib.castle_test_prepare(self.e,485601,4851001,0),1)
  self.fail=True;self.assertEqual(lib.castle_test_prepare(self.e,485601,4856044,0),5)
  self.assertEqual(self.saved,before);self.fail=False
  self.assertEqual(lib.castle_test_prepare(self.e,485601,4856044,0),0)
  self.assertEqual(self.score(4851001).trophies,7)
  self.assertEqual(self.begin(2,4856044,(Card(100,1),)),0)
  self.assertEqual(lib.castle_test_prepare(self.e,485601,4856001,0),3)
if __name__=='__main__':unittest.main(defaultTest='TestSlot')
