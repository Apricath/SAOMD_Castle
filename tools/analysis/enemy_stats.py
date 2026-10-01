"""Inspect fixed 128-byte enemy level-stat records and passive references."""
from tools.build.config import cfg, ROOT as PROJECT
import json,sys,zipfile,struct,collections
from pathlib import Path
from tools.build.data.flatbuffer_tools import Data
catalog={x['id']:x for x in json.loads((cfg.analysis/'enemy_catalog.json').read_text(encoding='utf8'))}
rows=[]
with zipfile.ZipFile(cfg.apk) as z:
 for name in sorted(set(x['file'] for x in catalog.values())):
  d=Data(z.read(name))
  for t in d.vector(d.root,0):
   eid=d.number(t,0);p=d.target(t,16)
   if not p:continue
   stats=[struct.unpack_from('<32I',d.raw,p+4+i*128) for i in range(d.u32(p))]
   buffs=[d.scalars(b) for b in d.vector(t,31)]
   rows.append({'id':eid,'name':catalog[eid]['name'],'stats':stats,'buffs':buffs})
(cfg.analysis/'enemy_stats.json').write_text(json.dumps(rows),encoding='utf8')
for i in range(10,14):
 different=[(r['id'],r['name'],r['stats'][0][i]) for r in rows if r['stats'] and r['stats'][0][i]!=10000]
 print(i,len(different),different[:15])
print('passives',[(r['id'],r['name'],r['buffs']) for r in rows if r['id'] in (1010231,1040293,1040296)])
