from tools.build.config import cfg, ROOT as PROJECT
import sys,json
from pathlib import Path
ROOT=PROJECT
from tools.build.data.flatbuffer_tools import Data
import zipfile
stage=Data((cfg.resources/'patched_assets/stage.bin').read_bytes())
with zipfile.ZipFile(cfg.apk) as z:bg=Data(z.read('assets/en/data/background.bin'))
widths={bg.number(t,0):bg.number(t,2) for t in bg.vector(bg.root,0)}
quests={q['quest_key'] for e in json.loads((cfg.resources/'normalized_contract.json').read_text()) for q in e['segments']}
rows=[]
for g in stage.vector(stage.root,1):
 if stage.number(g,0) in quests:
  for t in stage.vector(g,1):
   width=widths[stage.number(t,2)];assert 128<width<100000,width
   rows.append((stage.number(t,0),width))
assert len(rows)==1200
(cfg.generated/'exits.h').write_text('// Generated from each Castle stage background width.\nstatic const struct { unsigned stage; float width; } castle_exits[]={\n'+''.join(' {%d,%d.0f},\n'%r for r in sorted(rows))+'};\n')
print('Exit widths:',len(rows),'range',min(w for _,w in rows),max(w for _,w in rows))
