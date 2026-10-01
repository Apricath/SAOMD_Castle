"""Audit complete, immediate-spawn encounters without modifying game assets."""
from tools.build.config import cfg, ROOT as PROJECT
import json,sys,zipfile
from pathlib import Path
from tools.build.data.flatbuffer_tools import Data
catalog={x['id']:x for x in json.loads((cfg.analysis/'enemy_catalog.json').read_text(encoding='utf8'))}
stage=Data(zipfile.ZipFile(cfg.apk).read('assets/en/data/stage.bin'))
out=[]
for g in stage.vector(stage.root,1):
 for t in stage.vector(g,1):
  sid=stage.number(t,0);q=stage.number(t,1)
  if sid!=q*100+1 or any(k in stage.fields(t) for k in (12,13,24,25)):continue
  mobs=[p for p in stage.vector(t,9) if stage.number(p,1,byte=True)==1]
  if not mobs or any(stage.number(p,8,byte=True)!=1 or stage.number(p,7) not in catalog for p in mobs):continue
  for p in mobs:
   e=catalog[stage.number(p,7)]
   out.append({'stage':sid,'background':stage.number(t,2),'spawn':p,'enemy':e['id'],'name':e['name'],'model':e['model'],'element':e['fields'].get('5',1),'fields':stage.scalars(p)})
(cfg.analysis/'encounter_candidates.json').write_text(json.dumps(out,indent=2),encoding='utf8')
for model in (10400,11900,12300,12400,21000):
 rows=[r for r in out if r['model']==model]
 print(model,len(rows),sorted(set(r['name'] for r in rows)))
print('total',len(out))
