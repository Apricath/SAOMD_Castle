"""Original solo encounters admitted using Castle's conservative AI criteria."""
from collections import Counter
from tools.analysis.boss_ai_inventory import inspect
from tools.build.data.encounters import NORMAL
from tools.build.data.crypto import text
from tools.build.data.flatbuffer_tools import Data

def pool(z, catalog, stats, ai):
    stage=Data(z.read('assets/en/data/stage.bin'))
    quests=Data(z.read('assets/en/data/quest.bin'))
    objectives={quests.number(t,3):text(quests,t,10) for t in quests.vector(quests.root,0)}
    headers={ai.number(t,0):t for t in ai.vector(ai.root,0)}
    groups={ai.number(t,0):t for t in ai.vector(ai.root,1)}
    graphs={}; selected={}; rejected=Counter()
    for group in stage.vector(stage.root,1):
        for t in stage.vector(group,1):
            sid=stage.number(t,0)
            spawns=[p for p in stage.vector(t,9) if stage.number(p,1,byte=True)==1]
            for p in spawns:
                eid=stage.number(p,7);c=catalog.get(eid);st=stats.get(eid)
                if not c or not st or not st['stats'] or st['buffs']:continue
                normal=(c['model'] in NORMAL and c['fields'].get('30')==1
                        and all(r[0]>>16==1 for r in st['stats'])
                        and not c['name'].startswith(('Giant ','Large ')) and 'Glutton' not in c['name'])
                boss=c['model'] not in NORMAL and not c['fields'].get('30') and min(r[0]>>16 for r in st['stats'])>=4
                if not (normal or boss):continue
                if boss and objectives.get(sid//100) not in ('Defeat All Enemies','Defeat Boss'):continue
                if boss and len(spawns)!=1:continue
                if boss and (any(stage.number(p,f) for f in (12,15,16,21)) or any(stage.vector(t,f) for f in (11,12,13))):continue
                aid,mode=stage.number(p,5),stage.number(p,6)
                if aid not in headers:continue
                key=(aid,mode)
                if key not in graphs:graphs[key]=inspect(ai,groups[ai.number(headers[aid],1)],aid,mode)
                g=graphs[key]
                if (g['missing_modes'] or g['mode_flags_6_7'] or g['action_kind_7_rows'] or
                    any(not v for v in g['actions'].values()) or
                    (boss and len({a for actions in g['actions'].values() for a in actions})<2) or
                    any(r.get('4') not in (1,2) for r in g['event_rows'])):
                    rejected['special_or_complex_ai']+=1;continue
                if (aid,mode) in ((210000106,29),(205000119,78),(124000114,111),(127000105,17)) or c['model']==20600:continue
                element=c['fields'].get('5',0)
                if not 1<=element<=7:continue
                # Keep named variants and their complete original AI together.
                # Prefer the least complex admitted graph for duplicate names.
                key=(int(boss),c['model'],element,c['name'])
                rank=(len(g['reachable_modes']),min(abs((r[0]&65535)-100) for r in st['stats']),sid,eid)
                entry=dict(source=eid,stage=sid,element=element,boss=bool(boss),model=c['model'],name=c['name'],ai=aid,mode=mode,spawn={str(f):v[0] for f,v in stage.scalars(p).items()},rank=rank)
                if key not in selected or rank<selected[key]['rank']:selected[key]=entry
    # As in Castle/FIX4, ordinary same-model variants use an admitted model AI.
    # Keep their original visual identity/element; never recolour a row.
    donors={}
    for entry in selected.values():
        if not entry['boss']:
            m=entry['model']
            if m not in donors or entry['rank']<donors[m]['rank']:donors[m]=entry
    for c in catalog.values():
        st=stats.get(c['id']);donor=donors.get(c['model']);element=c['fields'].get('5',0)
        if (not donor or not st or not st['stats'] or st['buffs'] or c['fields'].get('30')!=1
            or not 1<=element<=7 or any(r[0]>>16!=1 for r in st['stats'])
            or c['name'].startswith(('Giant ','Large ')) or 'Glutton' in c['name']):continue
        key=(0,c['model'],element,c['name'])
        if key not in selected:
            selected[key]=dict(donor,source=c['id'],element=element,name=c['name'],ai_source=donor['source'],spawn=dict(donor['spawn']))
    result=sorted(selected.values(),key=lambda x:(x['boss'],x['element'],x['model'],x['source']))
    for boss in (False,True):
        for element in range(1,8):assert any(e['boss']==boss and e['element']==element for e in result),(boss,element)
    return result
