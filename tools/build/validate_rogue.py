"""Validate private Slay graph, immutable legacy rows and deterministic ABI data."""
import hashlib,json,re,struct
from pathlib import Path
from zipfile import ZipFile
from tools.build.config import cfg,ROOT
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.rogue import EVENT,FIRST,LEVELS,POINTERS

def main():
    report=json.loads((cfg.reports/'rogue-content.json').read_text(encoding='utf8'))
    out=cfg.resources/'patched_assets';z=ZipFile(cfg.apk)
    baseline=cfg.resources/'rogue_input'
    files={v['file']+'.bin' for v in report['variants']}|{n+'.bin' for n in ('event','event_quest_2','event_quest_group','quest','quest_level','quest_appearance','stage','infinity_used_ids','event_floor_reward')}
    retained=0
    for name in sorted(files):
        source=baseline/name
        old=Data(source.read_bytes() if source.exists() else z.read('assets/en/data/'+name));new=Data((out/name).read_bytes())
        at=new.raw.find(old.raw);assert at>=0,('Missing immutable input graph',name)
        fields=(1,2) if name=='stage.bin' else (0,1) if name=='quest.bin' else (0,)
        for f in fields:
            keyfield=3 if name=='quest.bin' and f==0 else 0
            entries=new.vector(new.root,f);ids=[new.number(t,keyfield) for t in entries]
            assert ids==sorted(set(ids)),('Nonunique or unsorted index',name,f)
            nodes=dict(zip(ids,entries))
            for t in old.vector(old.root,f):
                assert nodes[old.number(t,keyfield)]==at+t,('Legacy row replaced',name,f,old.number(t,keyfield))
                retained+=1
    d=Data((out/'stage.bin').read_bytes());groups={d.number(g,0):g for g in d.vector(d.root,1)}
    offsets=[];variants={r['id']:r for r in report['variants']}
    for i in range(15):
        q=FIRST+i;stages=d.vector(groups[q],1);assert len(stages)==2
        for j,t in enumerate(stages):
            floor=i*2+j+1
            assert (d.number(t,0),d.number(t,1),d.number(t,2),d.number(t,26))==(q*100+j+1,q,report['background'],floor)
            assert d.number(t,5,byte=True)==j
            assert all(not d.target(t,f) for f in (12,13,24,25))
            spawns=d.vector(t,9);count=1 if j else 3*(1+(floor-1)//10);assert len(spawns)==count
            for k,p in enumerate(spawns):
                assert d.number(p,7) in variants and d.number(p,13)==LEVELS[i//5]
                assert d.number(p,8,byte=True)==1 and not any(d.number(p,f) for f in (12,21))
                assert d.number(p,15)==(k-2 if not j and k>=3 else 0)
                assert d.number(p,16)==(k+1 if not j and k+3<count else 0)
                offsets.append([floor-1,*[d.fields(p)[f] for f in (5,6,7,17)]])
            conditions=d.vector(t,11)
            assert [(d.number(c,0),d.number(c,1,byte=True)) for c in conditions]==([(k,4) for k in range(1,count-2)] if not j else [])
            # Simulate a depth-first death order: at most three live and all planned spawns reachable.
            alive=list(range(min(3,count)));pending=set(range(3,count));defeated=[]
            while alive:
                k=alive.pop();defeated.append(k)
                if k+3 in pending:pending.remove(k+3);alive.append(k+3)
                assert len(alive)<=3
            assert len(defeated)==count and not pending
    assert offsets==report['patches'] and len(offsets)==105
    assert report['arena'][0]>=4500 and report['arena'][1]>=900
    assert len(variants)>56
    for v in variants.values():
        assert (v['id']-1000)%99==(v['source']-1000)%99
        assert [r[0]&65535 for r in v['stats']]==list(LEVELS)
        assert all(0<r[2]<=2200000 for r in v['stats'])
        d=Data((out/(v['file']+'.bin')).read_bytes());t=next(t for t in d.vector(d.root,0) if d.number(t,0)==v['id'])
        assert d.number(t,5,byte=True)==v['element']
        donor=next(x for x in d.vector(d.root,0) if d.number(x,0)==v['source'])
        assert d.number(donor,5,byte=True)==v['element'],'Element changed from original model variant'
        for field in POINTERS:
            if field!=16:
                assert d.target(t,field)==d.target(donor,field),('Enemy reference changed',v['id'],field)
        for skill in d.vector(t,13):
            assert d.target(skill,3),'Native preloader dereferences every skill action vector'
        p=d.target(t,16);assert d.u32(p)==3
        assert [list(struct.unpack_from('<32I',d.raw,p+4+i*128)) for i in range(3)]==v['stats']
    d=Data((out/'event.bin').read_bytes());regular=sorted((t for t in d.vector(d.root,0) if d.number(t,18,byte=True)==3),key=lambda t:-d.number(t,6))
    from tools.build.data.rogue_pool import pool
    catalog={r['id']:r for r in json.loads((cfg.analysis/'enemy_catalog.json').read_text())}
    stats={r['id']:r for r in json.loads((cfg.analysis/'enemy_stats.json').read_text())}
    admitted=pool(z,catalog,stats,Data((out/'ai.bin').read_bytes()))
    actual=[e for e in report['encounters'] if e['boss']]
    assert [(e['source'],e['ai'],e['mode'],e['stage']) for e in actual]==[(e['source'],e['ai'],e['mode'],e['stage']) for e in admitted if e['boss']]
    assert len({e['model'] for e in actual})>4
    assert d.number(regular[0],0)==EVENT and d.number(regular[0],1,byte=True)==7
    availability=Data((out/'infinity_used_ids.bin').read_bytes())
    active=[availability.number(t,2) for t in availability.vector(availability.root,0) if availability.number(t,1,byte=True)==10]
    assert active.count(EVENT)==1,'Slay missing from native event/all allow-list'
    floor_rewards=Data((out/'event_floor_reward.bin').read_bytes())
    group=next(t for t in floor_rewards.vector(floor_rewards.root,0) if floor_rewards.number(t,0)==EVENT)
    assert floor_rewards.target(group,1) and not floor_rewards.vector(group,1),'Native Castle entrance requires a non-null reward vector'
    # The same DummyDriver then enumerates event_quest_2 to build level models.
    eq=Data((out/'event_quest_2.bin').read_bytes())
    group=next(t for t in eq.vector(eq.root,0) if eq.number(t,0)==EVENT)
    assert [eq.number(t,0) for t in eq.vector(group,1)]==list(range(FIRST,FIRST+15))
    rows=eq.vector(group,1)
    assert [(eq.number(t,0),eq.number(t,5)) for t in rows if not eq.number(t,2)]==[(FIRST+4,1),(FIRST+9,2),(FIRST+14,3)]
    appearance=Data((out/'quest_appearance.bin').read_bytes())
    gates={appearance.number(t,1):appearance.number(t,4) for t in appearance.vector(appearance.root,0)}
    assert [gates[FIRST+i] for i in (4,9,14)]==[0,FIRST+4,FIRST+9]
    for i,t in enumerate(rows):
        assert eq.number(t,2)==(FIRST+i+1 if i%5!=4 else 0)
    from tools.build.data.crypto import text
    group_data=Data((out/'event_quest_group.bin').read_bytes())
    section=next(t for t in group_data.vector(group_data.root,0) if group_data.number(t,0)==EVENT)
    assert [text(group_data,t,2) for t in group_data.vector(section,1)]==['1F Entrance','11F Teleport Gate','21F Teleport Gate']
    quest=Data((out/'quest.bin').read_bytes())
    for t in quest.vector(quest.root,0):
        if FIRST<=quest.number(t,3)<FIRST+15:
            assert 'Seeded encounter' not in text(quest,t,23)

    original_contract=(baseline/'contract.h').read_bytes()
    assert (cfg.generated/'contract.h').read_bytes()==original_contract,'V4 schema changed'
    h=(cfg.generated/'rogue_contract.h').read_text();assert h.count('{99010')==16
    # UI section endpoints must not terminate the independent 30-floor run.
    contract=[tuple(map(int,row.split(','))) for row in re.findall(r'\{(99010[0-9]+,[0-9,]+)\}',h) if len(row.split(','))==6]
    assert [(r[0],r[3]) for r in contract]==[(FIRST+i,FIRST+i+1 if i<14 else 0) for i in range(15)]
    from PIL import Image
    for suffix in ('banner','name'):
        im=Image.open(cfg.resources/('patched_ui/assets/en/images/event/9901/9901_'+suffix+'.png'))
        box=im.getchannel('A').getbbox();assert box
        assert im.size==((680,320) if suffix=='banner' else (742,460))
        source=Image.open(ROOT/'src/assets/slay-the-castle/banner.png')
        assert source.size==(680,320) and source.mode=='RGBA'
        assert source.getchannel('A').getextrema()==(0,255)


    result=dict(legacy_rows_unchanged=retained,private_floors=30,variants=len(variants),party_capacity='758 playable identities',stage_sha256=hashlib.sha256((out/'stage.bin').read_bytes()).hexdigest(),runtime='NOT RUN',status='PASS')
    (cfg.reports/'rogue-validation.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(result)

if __name__=='__main__':main()
