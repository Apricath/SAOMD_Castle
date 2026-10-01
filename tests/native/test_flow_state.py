import ctypes as c,sys,unittest
from pathlib import Path
from tests.native.test_scoring import Scoring,lib,Card
lib.castle_resume_entry.argtypes=[c.c_void_p,c.c_uint32,c.c_uint32]
lib.castle_resume_entry.restype=c.c_uint32
class FlowState(Scoring):
 def test_reset_before_any_battle_is_persistent_and_atomic(self):
  self.assertEqual(lib.castle_reset_all(self.e,485601),0)
  self.reload()
  self.assertEqual(lib.castle_current(self.e,485601,4856009),4856001)
  self.assertEqual(lib.castle_cleared_floor(self.e,485601),0)
  self.assertEqual(lib.castle_unlocked(self.e,485601,4856010),0)
  before=self.saved
  self.assertEqual(lib.castle_reset_all(self.e,999999),1)
  self.assertEqual(self.saved,before)
  self.fail=True
  self.assertEqual(lib.castle_reset_all(self.e,485601),5)
  self.assertEqual(self.saved,before)
 def test_completed_section_replay_preserves_history_and_unlock_after_reload(self):
  for i in range(9):
   self.assertEqual(self.begin(i+1,4856001+i,(Card(i+22000,1),)),0)
   self.assertEqual(self.finish_score(20,request=i+1),0)
  self.assertEqual(lib.castle_current(self.e,485601,4856009),0)
  self.fail=True
  self.assertEqual(lib.castle_reset(self.e,485601,4856009),5)
  self.assertEqual(lib.castle_current(self.e,485601,4856009),0)
  self.fail=False
  self.assertEqual(lib.castle_reset(self.e,485601,4856009),0)
  self.reload()
  self.assertEqual(lib.castle_current(self.e,485601,4856009),4856001)
  self.assertEqual(lib.castle_cleared_floor(self.e,485601),20)
  self.assertEqual(lib.castle_unlocked(self.e,485601,4856010),1)
  self.assertEqual(self.score(4856009).trophies,7)
  self.assertEqual(self.begin(10,4856010,(Card(23000,1),)),0)
  self.assertEqual(self.finish_score(20,request=10),0)
  self.assertEqual(lib.castle_reset_all(self.e,485601),0)
  self.reload()
  self.assertEqual(lib.castle_cleared_floor(self.e,485601),0)
  self.assertEqual(lib.castle_unlocked(self.e,485601,4856010),0)
  self.assertEqual(self.score(4856009).trophies,0)
 def test_same_section_entry_routes_to_floor4(self):
  self.assertEqual(lib.castle_resume_entry(self.e,485601,4856009),0)
  self.begin();self.finish_score(20)
  for selected in [4856001,4856002,4856009]:self.assertEqual(lib.castle_resume_entry(self.e,485601,selected),4856002)
  self.reload();self.assertEqual(lib.castle_resume_entry(self.e,485601,4856009),4856002)
  self.assertEqual(lib.castle_resume_entry(self.e,485601,4856010),0)
 def test_floor20_checkpoint_and_previous_section(self):
  for i in range(8):
   self.assertEqual(self.begin(i+1,4856001+i,(Card(i+20000,1),)),0)
   self.assertEqual(self.finish_score(20,request=i+1),0)
  self.assertEqual(lib.castle_resume_entry(self.e,485601,4856009),4856009)
  self.assertEqual(self.begin(9,4856009,(Card(90000,1),)),0);self.finish_score(20,request=9)
  self.assertEqual(self.begin(10,4856010,(Card(90001,1),)),0);self.finish_score(20,request=10)
  self.assertEqual(lib.castle_resume_entry(self.e,485601,4856009),0)
  self.assertEqual(lib.castle_resume_entry(self.e,485601,4856018),4856011)
 def test_reset_all_has_no_resume_and_keeps_schema4(self):
  self.begin();self.finish_score(20)
  self.assertEqual(lib.castle_reset_all(self.e,485601),0);self.reload()
  self.assertEqual(lib.castle_resume_entry(self.e,485601,4856009),0)
  self.assertEqual(lib.castle_frontier(self.e,485601),4856001)
  self.assertEqual(self.score(4856001).trophies,0)
 def test_resume_does_not_cross_castles_or_accept_unknown_keys(self):
  self.begin();self.finish_score(20)
  for event,key in [(485101,4856009),(485601,4851009),(485601,0),(485601,9999999)]:
   self.assertEqual(lib.castle_resume_entry(self.e,event,key),0)
if __name__=='__main__':unittest.main(defaultTest='FlowState')
