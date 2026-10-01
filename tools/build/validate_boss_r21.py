"""Check exact R21 spawn scope, ordinary profiles, and special-enemy removal."""
import json
import struct
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.boss_r21 import TARGETS, IMMEDIATE, REPLACEMENTS
from tools.build.data.boss_hp import hp_ceiling
from tools.analysis.boss_ai_inventory import inspect

def main():
 out=cfg.resources/'patched_assets';d=Data((out/'stage.bin').read_bytes())
 stages={d.number(t,0):t for g in d.vector(d.root,1) for t in d.vector(g,1)}
 report=json.loads((cfg.resources/'boss_r21_audit.json').read_text())
 assert {(r['stage'],r['index']) for r in report}==set(TARGETS)|{(s,0) for s in IMMEDIATE}
 for r in report:
  s=d.vector(stages[r['stage']],9)[r['index']]
  expected=dict(r['after'])
  from tools.build.data.boss_arena import STAGE, ENEMY, AI, MODE
  if r['stage']==STAGE:expected.update({'7':ENEMY,'5':AI,'6':MODE})
  assert all(d.number(s,int(f))==v for f,v in expected.items()),r
 # Every additional profile has a closed ordinary mode with multiple choices.
 ai=Data((out/'ai.bin').read_bytes());headers={ai.number(t,0):t for t in ai.vector(ai.root,0)}
 groups={ai.number(t,0):t for t in ai.vector(ai.root,1)}
 for aid in {r[3] for r in TARGETS.values()}:
  g=groups[ai.number(headers[aid],1)];graph=inspect(ai,g,aid,1)
  assert graph['reachable_modes']==[1] and not graph['missing_modes'],graph
  assert not graph['mode_flags_6_7'] and not graph['action_kind_7_rows'],graph
  assert len({ai.number(c,10) for c in ai.vector(g,3) if ai.number(c,7)})>=2
  assert all(not ai.number(e,53) and ai.number(e,4,byte=True)==2 and ai.number(e,14)==1 for e in ai.vector(g,4))
 variants=json.loads((cfg.resources/'enemy_variants.json').read_text())
 for old,new in REPLACEMENTS.items():
  v=next(v for v in variants if v['id']==new);enemy=Data((out/v['file'].removeprefix('assets/en/data/')).read_bytes())
  t=next(t for t in enemy.vector(enemy.root,0) if enemy.number(t,0)==new)
  assert not enemy.number(t,30,byte=True)
  p=enemy.target(t,16);rows=[struct.unpack_from('<32I',enemy.raw,p+4+i*128) for i in range(enemy.u32(p))]
  assert all(r[2]>1000000 and r[5]<10000 for r in rows) # no 54 HP / 14M defense challenge stats
  assert [list(r) for r in rows]==v['stats']
  for (sid,index),expected in TARGETS.items():
   if expected[0]!=old:continue
   spawns=d.vector(stages[sid],9);s=spawns[index]
   assert max(r[2] for r in rows)<=hp_ceiling(d.number(s,13),len(spawns))
 for sid,t in stages.items():
  for i,s in enumerate(d.vector(t,9)):
   if d.number(s,5) in {r[3] for r in TARGETS.values()}:assert (sid,i) in TARGETS
   if d.number(s,7) in REPLACEMENTS.values():assert (sid,i) in TARGETS
 result=dict(status='PASS',repaired_spawns=len(report),activity_ai_spawns=len(TARGETS),immediate_stages=sorted(IMMEDIATE),enemy_replacements=REPLACEMENTS,runtime='NOT RUN')
 (cfg.reports/'boss_r21_validation.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result))

if __name__=='__main__':main()
