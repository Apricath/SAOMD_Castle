from tools.build.config import cfg, ROOT as PROJECT
import collections,json
from pathlib import Path
ROOT = cfg.resources
from tools.build.data.routes import contract
events=contract()
plans=[];rows=[]
for event in events:
 groups=collections.defaultdict(list)
 for q in event['segments']:groups[q['section']].append(q)
 for section,quests in sorted(groups.items()):
  quests.sort(key=lambda q:q['stages'][0]['floor'])
  index=len(plans)
  plans.append((event['event'],section,quests[0]['quest_key'],len(quests)))
  for pos,q in enumerate(quests):
   rows.append((q['quest_key'],index,pos,quests[pos+1]['quest_key'] if pos+1<len(quests) else 0,q['stages'][0]['floor'],q['stages'][-1]['floor']))
out=cfg.generated;out.mkdir(exist_ok=True)
code='// Generated from original APK checkpoint contracts.\n'
code+='typedef struct { unsigned event,section,first,count; } CastlePlan;\n'
code+='typedef struct { unsigned key,plan,position,next,first_floor,last_floor; } CastleQuest;\n'
code+='static const CastlePlan castle_plans[]={\n'+''.join(' {%s},\n'%','.join(map(str,r)) for r in plans)+'};\n'
code+='static const CastleQuest castle_quests[]={\n'+''.join(' {%s},\n'%','.join(map(str,r)) for r in rows)+'};\n'
(out/'contract.h').write_text(code,encoding='utf8')
print({'plans':len(plans),'quests':len(rows)})
