"""R21 refuses drift and preserves unrelated Boss/non-Boss spawn records."""
import unittest
import flatbuffers
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor
from tools.build.data.boss_r21 import TARGETS, IMMEDIATE, patch_stages

def fixture():
 b=flatbuffers.Builder(32);b.StartObject(0);r=b.EndObject();b.Finish(r)
 ed=ExactEditor(Data(bytes(b.Output())));stages=[]
 for sid in sorted({s for s,_ in TARGETS}|IMMEDIATE|{123}):
  keys=sorted(k for k in TARGETS if k[0]==sid) or [(sid,0)];spawns=[]
  for key in keys:
   enemy,ai,mode,_=TARGETS.get(key,(1240094,990000301,1,0))
   spawns.append(ed.table({0:(sid+key[1],4),1:(1,1),5:(ai,4),6:(mode,4),7:(enemy,4),
                           15:(int(sid in IMMEDIATE),4),16:(1 if sid==485302801 else 0,4),19:(87654321,4)}))
  stages.append(ed.table({0:(sid,4)},{9:ed.vector(spawns)}))
 group=ed.table({0:(1,4)},{1:ed.vector(stages)})
 return ed.finish(ed.table({},{1:ed.vector([group])}))

class BossR21(unittest.TestCase):
 def test_scope_and_unknown_fields(self):
  raw=fixture();patched,report=patch_stages(raw);old=Data(raw);new=Data(patched)
  shift=len(patched)-len(raw);self.assertEqual(patched[shift:],raw)
  a={old.number(t,0):t for g in old.vector(old.root,1) for t in old.vector(g,1)}
  b={new.number(t,0):t for g in new.vector(new.root,1) for t in new.vector(g,1)}
  self.assertEqual(b[123],a[123]+shift)
  for sid in b:
   for s in new.vector(b[sid],9):self.assertEqual(new.number(s,19),87654321)
  self.assertEqual(len(report),9)
 def test_double_patch_and_unknown_ai_refused(self):
  raw=fixture()
  with self.assertRaises(AssertionError):patch_stages(patch_stages(raw)[0])
  d=Data(raw);t=next(t for g in d.vector(d.root,1) for t in d.vector(g,1) if d.number(t,0)==480404704)
  s=d.vector(t,9)[0];changed=bytearray(raw);p=d.fields(s)[5];changed[p:p+4]=(123).to_bytes(4,'little')
  with self.assertRaises(AssertionError):patch_stages(bytes(changed))

if __name__=='__main__':unittest.main()
