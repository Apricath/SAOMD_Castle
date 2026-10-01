"""Exercise the native state implementation, including restart/failed writes."""
import ctypes as c
import unittest
from pathlib import Path
from tools.build.config import cfg
lib=c.CDLL(str(cfg.host/'state-host.dll'))
class Card(c.Structure):_fields_=[('id',c.c_uint32),('attribute',c.c_uint32)]
class Status(c.Structure):_fields_=[('used',c.c_uint32),('dead',c.c_uint32)]
Sink=c.CFUNCTYPE(c.c_int,c.c_void_p,c.c_size_t,c.c_void_p)
lib.castle_create.argtypes=[c.c_void_p,c.c_size_t,Sink,c.c_void_p];lib.castle_create.restype=c.c_void_p
lib.castle_destroy.argtypes=[c.c_void_p]
for name in ['castle_current','castle_reset','castle_unlocked']:
 getattr(lib,name).argtypes=[c.c_void_p,c.c_uint32,c.c_uint32]
lib.castle_card_status.argtypes=[c.c_void_p,c.c_uint32,Card];lib.castle_card_status.restype=Status
lib.castle_begin.argtypes=[c.c_void_p,c.c_uint32,c.c_uint32,c.POINTER(Card),c.c_uint32,c.c_uint32]
lib.castle_dead.argtypes=[c.c_void_p,c.c_uint32,Card]
lib.castle_finish.argtypes=[c.c_void_p,c.c_uint32,c.c_uint32]
lib.castle_recover.argtypes=[c.c_void_p]
lib.castle_started.argtypes=[c.c_void_p,c.c_uint32]
for name in ['castle_frontier','castle_cleared_floor','castle_reset_all','castle_resume_quest']:
 getattr(lib,name).argtypes=[c.c_void_p,c.c_uint32]
A=Card(1001,1);B=Card(1001,2);C=Card(1002,1)
class NativeState(unittest.TestCase):
 def setUp(self):
  self.saved=None;self.fail=False
  def save(p,n,ctx):
   if self.fail:return 1
   self.saved=c.string_at(p,n);return 0
  self.sink=Sink(save);self.e=lib.castle_create(None,0,self.sink,None);self.assertTrue(self.e)
 def tearDown(self):lib.castle_destroy(self.e)
 def begin(self,request=1,quest=4856001,party=(A,B,C),event=485601):
  return lib.castle_begin(self.e,event,quest,(Card*len(party))(*party),len(party),request)
 def finish(self,request=1,outcome=0):return lib.castle_finish(self.e,request,outcome)
 def status(self,card=A,quest=4856001):
  s=lib.castle_card_status(self.e,quest,card);return (s.used,s.dead)
 def reload(self):
  lib.castle_destroy(self.e);raw=c.create_string_buffer(self.saved)
  self.e=lib.castle_create(raw,len(self.saved),self.sink,None);self.assertTrue(self.e)
 def test_all_members_charged_and_retreat_not_refunded(self):
  self.assertEqual(self.begin(),0)
  for x in [A,B,C]:self.assertEqual(self.status(x),(1,0))
  self.assertEqual(self.finish(),0);self.assertEqual(self.begin(2),0);self.assertEqual(self.finish(2),0)
  self.assertEqual(self.begin(3),4)
 def test_attribute_identity(self):
  self.assertEqual(self.begin(party=(A,)),0);self.assertEqual(self.status(B),(0,0))
 def test_death_survives_clear_and_reload(self):
  self.begin();self.assertEqual(lib.castle_dead(self.e,1,A),0);self.reload()
  self.assertEqual(self.status(A),(1,1));self.assertEqual(self.finish(outcome=1),0)
  self.assertEqual(lib.castle_current(self.e,485601,4856009),4856002)
  self.assertEqual(self.begin(2,4856002,(A,)),4)
  self.assertEqual(self.begin(2,4856002,(B,)),0)
 def test_interrupted_attempt_retries_without_refund(self):
  self.begin();self.reload();self.assertEqual(lib.castle_recover(self.e),0)
  self.assertEqual(lib.castle_current(self.e,485601,4856009),4856001)
  self.assertEqual(self.begin(2),0);self.assertEqual(self.status(),(2,0))
 def clear_section(self,first=4856001,last=4856009,request=1,event=485601):
  for i,q in enumerate(range(first,last+1)):
   self.assertEqual(self.begin(request+i,q,(Card(3000+i,1),),event),0)
   self.assertEqual(self.finish(request+i,1),0)
 def test_sequential_lock_and_reset_scope(self):
  self.assertEqual(self.begin(1,4856010),1)
  self.assertEqual(lib.castle_unlocked(self.e,485601,4856010),0)
  self.clear_section()
  self.assertEqual(lib.castle_cleared_floor(self.e,485601),20)
  self.assertEqual(lib.castle_frontier(self.e,485601),4856010)
  self.assertEqual(self.begin(10,4856010),0);self.finish(10)
  self.assertEqual(lib.castle_reset(self.e,485601,4856009),0)
  self.assertEqual(self.status(),(0,0));self.assertEqual(self.status(quest=4856010),(1,0))
  self.assertEqual(self.begin(11,4856010),1)
 def test_unlock_is_not_an_active_attempt(self):
  self.assertEqual(lib.castle_resume_quest(self.e,485601),0)
  self.clear_section()
  self.reload()
  self.assertEqual(lib.castle_cleared_floor(self.e,485601),20)
  self.assertEqual(lib.castle_resume_quest(self.e,485601),0)
  self.assertEqual(self.begin(10,4856010),0)
  self.assertEqual(self.finish(10),0)
  self.reload()
  self.assertEqual(lib.castle_resume_quest(self.e,485601),4856010)
  self.assertEqual(lib.castle_reset_all(self.e,485601),0)
  self.assertEqual(lib.castle_resume_quest(self.e,485601),0)
 def test_reset_all_atomic_and_other_castle_untouched(self):
  self.begin();lib.castle_dead(self.e,1,A);self.finish()
  self.assertEqual(self.begin(2,4851001,(A,),485101),0);self.finish(2)
  self.fail=True;self.assertEqual(lib.castle_reset_all(self.e,485601),5)
  self.assertEqual(self.status(),(1,1))
  self.fail=False;self.assertEqual(lib.castle_reset_all(self.e,485601),0)
  self.reload();self.assertEqual(self.status(),(0,0));self.assertEqual(self.status(A,4851001),(1,0))
  self.assertEqual(lib.castle_frontier(self.e,485601),4856001)
 def test_all_castles_full_progress_and_restart(self):
  import json
  events=json.loads((cfg.resources/'normalized_contract.json').read_text())
  request=1
  for event in events:
   eid=event['event']
   for i,q in enumerate(event['segments']):
    key=q['quest_key']
    self.assertEqual(self.begin(request,key,(Card(10000+i,1),),eid),0)
    self.assertEqual(self.finish(request,1),0);request+=1
    self.assertEqual(lib.castle_cleared_floor(self.e,eid),q['stages'][-1]['floor'])
   self.assertEqual(lib.castle_frontier(self.e,eid),0)
  self.reload()
  for event in events:self.assertEqual(lib.castle_cleared_floor(self.e,event['event']),100)
  self.assertEqual(lib.castle_reset_all(self.e,485601),0)
  self.assertEqual(lib.castle_cleared_floor(self.e,485601),0)
  self.assertEqual(lib.castle_cleared_floor(self.e,485701),100)
 def test_idempotency_and_stale_callbacks(self):
  self.begin();self.assertEqual(self.begin(),0);self.assertEqual(self.status(),(1,0))
  self.finish();self.assertEqual(self.finish(),0);self.assertEqual(self.finish(outcome=1),7)
  self.assertEqual(self.begin(),7);self.assertEqual(lib.castle_dead(self.e,1,A),7)
 def test_reject_invalid_party_atomically(self):
  self.assertEqual(self.begin(party=(A,A)),2);self.assertEqual(self.status(),(0,0))
  self.assertEqual(self.begin(quest=4856002),1);self.assertEqual(self.status(),(0,0))
 def test_failed_write_does_not_charge_or_advance(self):
  self.fail=True;self.assertEqual(self.begin(),5);self.assertEqual(self.status(),(0,0))
  self.fail=False;self.begin();self.fail=True
  self.assertEqual(self.finish(outcome=1),5)
  self.assertEqual(lib.castle_current(self.e,485601,4856009),4856001)
 def test_reset_refuses_active_battle(self):
  self.begin();self.assertEqual(lib.castle_reset(self.e,485601,4856009),3)
  self.assertEqual(lib.castle_reset_all(self.e,485601),3)
 def test_restored_castles_have_independent_twenty_floor_sections(self):
  self.assertEqual(self.begin(1,4851001,(A,),485101),0);self.finish()
  self.assertEqual(self.status(A,4851009),(0,0))
  self.assertEqual(self.begin(2,4851009,(A,),485101),1)
  self.assertEqual(self.status(A,4851001),(1,0))
  self.assertEqual(self.status(A,4851009),(0,0))
 def test_completed_section_requires_explicit_reset(self):
  for i,q in enumerate(range(4856001,4856010)):
   self.assertEqual(self.begin(i+1,q,(Card(100+i,1),)),0)
   self.assertEqual(self.finish(i+1,1),0)
  self.assertEqual(lib.castle_current(self.e,485601,4856009),0)
  self.assertEqual(self.begin(10,4856009,(A,)),1)
  self.assertEqual(lib.castle_reset(self.e,485601,4856009),0)
  self.assertEqual(self.begin(10,4856001,(A,)),0)
 def test_fresh_attempt_and_reset_progress_display(self):
  self.assertEqual(lib.castle_started(self.e,4856009),0)
  self.begin();self.finish()
  self.assertEqual(lib.castle_started(self.e,4856009),1)
  self.assertEqual(lib.castle_started(self.e,4856018),0)
  self.reload();self.assertEqual(lib.castle_started(self.e,4856009),1)
  lib.castle_reset(self.e,485601,4856009)
  self.assertEqual(lib.castle_started(self.e,4856009),0)
if __name__=='__main__':unittest.main()
