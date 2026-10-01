"""Host-native transaction tests: boundaries, restart, migration and failure."""
import ctypes as c,json,struct,sys,unittest
from pathlib import Path
from tools.build.config import cfg
from tests.native.test_state import NativeState,Card,A,lib
class Score(c.Structure):_fields_=[('trophies',c.c_uint32),('rank',c.c_uint32),('clears',c.c_uint32),('seconds',c.c_float)]
class Result(c.Structure):_fields_=[('quest',c.c_uint32),('rank',c.c_uint32),('trophies',c.c_uint32),('valid',c.c_uint32),('seconds',c.c_float)]
lib.castle_rank.argtypes=[c.c_uint32,c.c_float]
lib.castle_finish_scored.argtypes=[c.c_void_p,c.c_uint32,c.c_uint32,c.c_float,c.c_uint32]
lib.castle_score.argtypes=[c.c_void_p,c.c_uint32];lib.castle_score.restype=Score
lib.castle_result.argtypes=[c.c_void_p];lib.castle_result.restype=Result
rules=json.loads((cfg.generated/'scoring.json').read_text(encoding='utf8'))['quests']
class Scoring(NativeState):
 def finish_score(self,seconds,deaths=0,request=1,outcome=1):return lib.castle_finish_scored(self.e,request,outcome,seconds,deaths)
 def score(self,key=4851001):return lib.castle_score(self.e,key)
 def start_sparkly(self,request=1):self.assertEqual(self.begin(request,4851001,(A,),485101),0)
 def test_all_original_boundaries(self):
  for r in rules:
   for i,cutoff in enumerate(r['cutoffs']):
    self.assertEqual(lib.castle_rank(r['quest'],cutoff-0.01),i+1)
    self.assertEqual(lib.castle_rank(r['quest'],cutoff),i+2)
  for bad in [float('nan'),float('inf'),-1]:self.assertEqual(lib.castle_rank(4851001,bad),0)
  self.assertEqual(lib.castle_rank(123,0),0)
 def test_s_a_b_c_and_no_death(self):
  for seconds,deaths,rank,mask in [(149.9,0,1,7),(150,0,2,6),(180,0,3,4),(210,0,4,4),(100,1,1,3),(150,1,2,2),(210,1,4,0)]:
   lib.castle_reset_all(self.e,485101)
   req=lib.castle_next_request(self.e)
   self.start_sparkly(req);self.assertEqual(self.finish_score(seconds,deaths,req),0);self.reload()
   s=self.score();self.assertEqual((s.rank,s.trophies,s.clears),(rank,mask,1))
 def test_observed_death_not_overridden_by_zero_summary(self):
  self.start_sparkly();self.assertEqual(lib.castle_dead(self.e,1,A),0)
  self.assertEqual(self.finish_score(10),0);self.assertEqual(self.score().trophies,3)
 def test_union_replay_and_section_reset_preserves_earned(self):
  self.start_sparkly();self.finish_score(190)
  self.assertEqual(self.score().trophies,4)
  lib.castle_reset(self.e,485101,4851001);self.reload()
  self.assertEqual(self.score().trophies,4)
  self.start_sparkly(2);self.finish_score(100,1,2)
  s=self.score();self.assertEqual((s.trophies,s.clears,s.rank),(7,2,1))
  self.finish_score(100,1,2);self.assertEqual(self.score().clears,2)
  self.assertEqual(lib.castle_result(self.e).trophies,3)
 def test_atomic_failure_and_retry(self):
  self.start_sparkly();before=self.saved;self.fail=True
  self.assertEqual(self.finish_score(40),5)
  self.assertEqual(self.saved,before);self.assertEqual(self.score().trophies,0)
  self.assertEqual(lib.castle_current(self.e,485101,4851001),4851001)
  self.fail=False;self.assertEqual(self.finish_score(40),0);self.reload()
  self.assertEqual(self.score().trophies,7)
  self.assertEqual(lib.castle_current(self.e,485101,4851001),4851002)
 def test_invalid_time_never_awards_or_advances(self):
  self.start_sparkly()
  for bad in [float('nan'),float('inf'),-1]:self.assertEqual(self.finish_score(bad),6)
  self.assertEqual(self.score().clears,0)
  self.assertEqual(lib.castle_current(self.e,485101,4851001),4851001)
 def test_retreat_and_interruption_do_not_award(self):
  self.start_sparkly();self.finish_score(10,outcome=0)
  self.assertEqual(self.score().clears,0)
  self.start_sparkly(2);self.reload();lib.castle_recover(self.e)
  self.assertEqual(self.score().clears,0)
 def test_full_reset_scoped_and_atomic(self):
  self.start_sparkly();self.finish_score(20)
  self.assertEqual(self.begin(2),0);self.finish_score(20,request=2)
  self.fail=True;self.assertEqual(lib.castle_reset_all(self.e,485101),5);self.assertEqual(self.score().trophies,7)
  self.fail=False;lib.castle_reset_all(self.e,485101);self.reload()
  self.assertEqual(self.score().trophies,0);self.assertEqual(self.score(4856001).trophies,7)
 def test_v2_migration_keeps_cards_and_progress_without_fabricating_trophies(self):
  self.start_sparkly();lib.castle_dead(self.e,1,A);self.finish_score(42)
  events=json.loads((cfg.resources/'normalized_contract.json').read_text(encoding='utf8'))
  plans=sum(len({s['section'] for s in e['segments']}) for e in events)
  old_header=9*4+3*8+plans*4
  # V4 adds 12 event records (event/run/attempted + 16-word rules) and active rules.
  new_header=old_header+c.sizeof(Result)+len(rules)*c.sizeof(Score)+12*(12+64)+64
  legacy=bytearray(self.saved[:old_header]+self.saved[new_header:]);struct.pack_into('<I',legacy,4,2)
  self.saved=bytes(legacy);self.reload()
  self.assertEqual(lib.castle_current(self.e,485101,4851001),4851002)
  self.assertEqual(self.status(A,4851001),(1,1));self.assertEqual(self.score().trophies,0)
  self.assertEqual(lib.castle_unlocked(self.e,485101,4851010),0)
 def test_group61_uses_actual_b_rank_third_mission(self):
  for r in rules:
   if r['missions'][2][1]!=1:continue
   # Reach the special checkpoint through the same engine path.
   key=r['quest'];event=r['event'];req=1
   while (current:=lib.castle_frontier(self.e,event))!=key:
    self.assertEqual(self.begin(req,current,(Card(req+10000,1),),event),0)
    self.assertEqual(self.finish(req,1),0);req+=1
   self.assertEqual(self.begin(req,key,(Card(55555,1),),event),0)
   self.assertEqual(self.finish_score(r['cutoffs'][1],1,req),0)
   self.assertEqual(self.score(key).trophies,4)
   break
 def test_section_27_total_survives_restart_and_unlocks_next(self):
  for i,key in enumerate(range(4851001,4851010)):
   self.assertEqual(self.begin(i+1,key,(Card(i+40000,1),),485101),0)
   self.assertEqual(self.finish_score(10,0,i+1),0)
  self.reload()
  self.assertEqual(sum(bin(self.score(k).trophies).count('1') for k in range(4851001,4851010)),27)
  self.assertEqual(lib.castle_unlocked(self.e,485101,4851010),1)
  self.assertEqual(lib.castle_unlocked(self.e,485101,4851019),0)
# A request counter is uint32, but the engine handle must never be truncated.
lib.castle_next_request.argtypes=[c.c_void_p];lib.castle_next_request.restype=c.c_uint32
if __name__=='__main__':
 unittest.main(defaultTest='Scoring')
