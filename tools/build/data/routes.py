"""Restore the two Castles flattened into ordinary quests in the fan APK."""
from tools.build.config import cfg, ROOT as PROJECT
import copy,json,struct,sys,zipfile
from pathlib import Path
HERE = cfg.resources
from tools.build.data.base_stages import ExactEditor
from tools.build.data.flatbuffer_tools import Data

def contract():
 events=json.loads((cfg.analysis/'castle_original_contract.json').read_text(encoding='utf8'))
 for event in events:
  event['type']=7
  sections={}
  for q in event['segments']:
   q['section']=(q['stages'][0]['floor']-1)//20+1
   assert q['section']==(q['stages'][-1]['floor']-1)//20+1
   sections.setdefault(q['section'],[]).append(q)
  for rows in sections.values():
   rows.sort(key=lambda q:q['stages'][0]['floor'])
   for i,q in enumerate(rows):q['next_quest_key']=rows[i+1]['quest_key'] if i+1<len(rows) else 0
 return events

def restore():
 events=contract()
 z=zipfile.ZipFile(cfg.apk)
 d=Data(z.read('assets/en/data/event.bin'));raw=bytearray(d.raw)
 for t in d.vector(d.root,0):
  if d.number(t,0) in (485101,485301):raw[d.fields(t)[1]]=7
 (HERE/'patched_assets/event.bin').write_bytes(raw)
 eq=Data(z.read('assets/en/data/event_quest_2.bin'));ed=ExactEditor(eq)
 routes={q['quest_key']:q for e in events for q in e['segments']}
 groups=[]
 for g in eq.vector(eq.root,0):
  if eq.number(g,0) not in {e['event'] for e in events}:groups.append(ed.old(g));continue
  rows=[]
  for t in eq.vector(g,1):
   q=routes[eq.number(t,0)]
   rows.append(ed.clone(t,changes={2:(q['next_quest_key'],4),5:(q['section'],4)}))
  groups.append(ed.clone(g,(1,),refs={1:ed.vector(rows)}))
 root=ed.clone(eq.root,(0,),refs={0:ed.vector(groups)})
 (HERE/'patched_assets/event_quest_2.bin').write_bytes(ed.finish(root))
 (HERE/'normalized_contract.json').write_text(json.dumps(events,indent=2),encoding='utf8')
 print('Restored Castle routes for Shadowy and Mirage; 60 independent sections')

if __name__=='__main__':restore()
