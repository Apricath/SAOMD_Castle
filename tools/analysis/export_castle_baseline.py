"""Export original Castle segment contracts; do not use R1/R2 merged data."""
from tools.build.config import cfg, ROOT as PROJECT
import json
import sys
import zipfile
from pathlib import Path
ROOT=cfg.analysis
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import text
from tools.build.data.domain import CASTLES,SOURCE

with zipfile.ZipFile(SOURCE) as z:
    def load(n):return Data(z.read('assets/en/data/'+n+'.bin'))
    event,eq,quest,stage=map(load,['event','event_quest_2','quest','stage'])
    er={event.number(t,0):t for t in event.vector(event.root,0)}
    qr={quest.number(t,3):t for t in quest.vector(quest.root,0)}
    sg={stage.number(g,0):stage.vector(g,1) for g in stage.vector(stage.root,1)}
    output=[]
    for group in eq.vector(eq.root,0):
        eid=eq.number(group,0)
        if eid not in CASTLES:continue
        rows=[]
        for t in eq.vector(group,1):
            q=eq.number(t,0)
            rows.append({'quest_key':q,'title':text(quest,qr[q],6),
                         'section':eq.number(t,5),'next_quest_key':eq.number(t,2),
                         'boss_data':eq.number(t,9),'preview':text(quest,qr[q],9),
                         'info':text(quest,qr[q],23),
                         'stages':[{'id':stage.number(s,0),'floor':stage.number(s,26),
                                    'background':stage.number(s,2),'template':stage.number(s,24),
                                    'enemy_group':stage.number(s,25)} for s in sg[q]]})
        output.append({'event':eid,'title':text(event,er[eid],2),
                       'type':event.number(er[eid],1,byte=True),'segments':rows})
(ROOT/'castle_original_contract.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'events':len(output),'segments':sum(len(x['segments']) for x in output)},indent=2))
