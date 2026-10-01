"""Verify installed Castle graphs against the preserved maps and rebuild audit."""
from tools.build.config import cfg, ROOT as PROJECT
import collections,json,sys,zipfile
from pathlib import Path
HERE = cfg.resources
from tools.build.data.encounters import Data,text,BANNER,is_normal
catalog={r['id']:r for r in json.loads((cfg.analysis/'enemy_catalog.json').read_text())}
stats={r['id']:r['stats'] for r in json.loads((cfg.analysis/'enemy_stats.json').read_text())}

variants=json.loads((HERE/'enemy_variants.json').read_text())
for e in variants:
 catalog[e['id']]=e;stats[e['id']]=e['stats']
 d=Data((HERE/'patched_assets'/e['file'].removeprefix('assets/en/data/')).read_bytes())
 row=next(t for t in d.vector(d.root,0) if d.number(t,0)==e['id'])
 assert (e['id']-1000)%99==(e['source_id']-1000)%99
 assert d.number(row,5,byte=True)==e['fields']['5']
 import struct
 p=d.target(row,16)
 actual=[list(struct.unpack_from('<32I',d.raw,p+4+i*128)) for i in range(d.u32(p))]
 assert actual==e['stats']

contract=json.loads((HERE/'normalized_contract.json').read_text())
audit=json.loads((HERE/'encounter_audit.json').read_text())
info=json.loads((HERE/'info_audit.json').read_text())
stage=Data((HERE/'patched_assets/stage.bin').read_bytes())
events=Data((HERE/'patched_assets/event.bin').read_bytes())
routes=Data((HERE/'patched_assets/event_quest_2.bin').read_bytes())
quests=Data((HERE/'patched_assets/quest.bin').read_bytes())
groups={stage.number(g,0):g for g in stage.vector(stage.root,1)}
event_rows={events.number(t,0):t for t in events.vector(events.root,0)}
route_rows={routes.number(g,0):{routes.number(t,0):t for t in routes.vector(g,1)} for g in routes.vector(routes.root,0)}
quest_rows={quests.number(t,3):t for t in quests.vector(quests.root,0)}
audits={(a['quest'],a['floor']):a for a in audit}
infos={a['quest']:a['rebuilt'] for a in info}
count=0
for event in contract:
 eid=event['event']
 assert events.number(event_rows[eid],1,byte=True)==7,eid
 sections=collections.defaultdict(list)
 for q in event['segments']:
  key=q['quest_key'];sections[q['section']].append(q)
  route=route_rows[eid][key]
  assert routes.number(route,2)==q['next_quest_key'],key
  assert routes.number(route,5)==q['section'],key
  assert text(quests,quest_rows[key],23)==infos[key]==q['info'].replace('Thurst','Thrust'),key
  rows=stage.vector(groups[key],1)
  assert len(rows)==len(q['stages']),key
  for row,original in zip(rows,q['stages']):
   floor=stage.number(row,26);a=audits[key,floor]
   assert floor==original['floor'],key
   assert stage.number(row,2)==original['background']==a['background'],key
   mobs=stage.vector(row,9)
   from tools.build.data.encounters import WEAPON,COUNTER,ELEMENT
   import re
   advice=' '.join(x for x in q['info'].splitlines() if 'Better for' in x)
   weak=[w for w in WEAPON if w in advice.replace('Thurst','Thrust')]
   required=[k for k,v in COUNTER.items() if re.search(r'\b'+v+r'\b',advice)]
   explicit=[k for k,v in ELEMENT.items() if re.search(r'\b'+v+r'(?:-Attr\.|-elem\.)',q['info'])]
   if 'Non, Earth-elem.' in q['info']:explicit=[1,7]
   if explicit:required=explicit
   if required:assert all(e['element'] in required for e in a['enemies']),(eid,floor,required)
   for e in a['enemies']:
    assert all(all(st[WEAPON[w]]>10000 for st in stats[e['id']]) for w in weak),(eid,floor,e['name'],weak)

   assert a['boss']==('DANGER' in q['info'] and floor==q['stages'][-1]['floor']),(eid,floor)
   if not a['boss']:assert all(is_normal(catalog[e['id']],stats[e['id']]) and e['hp_bars']==1 for e in a['enemies']),(eid,floor)
   assert [stage.number(m,7) for m in mobs]==[e['id'] for e in a['enemies']],key
   for mob in mobs:
    assert stage.number(mob,8,byte=True)==1,key
    assert stage.number(mob,14,byte=True)==(2 if a['boss'] else 1),key
    assert stage.number(mob,13)==a['level'],key
    if not a['boss']:assert not ({15,16}&stage.fields(mob).keys()),key
   if eid in BANNER and floor in (60,100):
    expected=BANNER[eid] if floor==100 else BANNER[eid][:1]
    names=[n for n,_ in expected]
    # R21 explicitly removes the 54-HP Golden challenge record on Mirage 100F.
    if (eid,floor)==(485301,100):
     from tools.build.data.boss_r21 import REPLACEMENTS
     assert a['enemies'][1]['id']==REPLACEMENTS[991193572]
     names[1]='The Gleam Eyes'
    assert [e['name'] for e in a['enemies']]==names,(eid,floor)
   count+=1
 assert set(sections)==set(range(1,6)),eid
 for section,segments in sections.items():
  assert [s['floor'] for q in segments for s in q['stages']]==list(range(section*20-19,section*20+1)),(eid,section)
assert count==1200 and len(infos)==534
report={'events':len(contract),'sections':len(contract)*5,'floors':count,'info_rows':len(infos),'maps_routes_spawns_info_banner_assignments':'PASS','runtime_all_encounters':'NOT_EXHAUSTIVELY_TESTED'}
(HERE/'data_validation.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report))
