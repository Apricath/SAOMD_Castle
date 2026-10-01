"""R24 private 30-floor graph. Old Castle tables and V4 contract stay intact."""
import json,re,struct
from zipfile import ZipFile
from PIL import Image,ImageOps
from tools.build.config import cfg,ROOT
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor
from tools.build.data.crypto import encrypt

EVENT,FIRST=990101,9901001
LEVELS=(80,100,120)
# Enemy skill groups, encrypted animation-name lists and byte metadata are
# relative references too; copying their numeric offsets corrupts new rows.
POINTERS=(1,2,4,8,13,14,15,16,23,24,31,34)

def main():
    out=cfg.resources/'patched_assets';z=ZipFile(cfg.apk)
    def load(name):
        p=out/(name+'.bin')
        raw=p.read_bytes() if p.exists() else z.read('assets/en/data/'+name+'.bin')
        snapshot=cfg.resources/'rogue_input'/(name+'.bin')
        if not snapshot.exists():snapshot.parent.mkdir(parents=True,exist_ok=True);snapshot.write_bytes(raw)
        return Data(raw)
    def publish(name,d,ed,root):
        p=out/(name+'.bin');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(ed.finish(root))
    stage=load('stage');stages={stage.number(t,0):t for g in stage.vector(stage.root,1) for t in stage.vector(g,1)}
    assert not any(FIRST<=stage.number(g,0)<FIRST+15 for g in stage.vector(stage.root,1)),'Use clean R23 resources'
    catalog={r['id']:r for r in json.loads((cfg.analysis/'enemy_catalog.json').read_text(encoding='utf8'))}
    stats={r['id']:r for r in json.loads((cfg.analysis/'enemy_stats.json').read_text(encoding='utf8'))}
    mob_stage=stages[485600201]
    mobs=stage.vector(mob_stage,9)
    fourth=next(p for p in stage.vector(stages[485600202],9) if stage.number(p,7)==1170104)
    templates=[(p,stage.number(p,7)) for p in [*mobs,fourth]]
    for sid,eid in [(485102402,1190202),(485601801,3010055),(485100202,2090004),(485100402,1220001)]:
        templates.append((stage.vector(stages[sid],9)[0],eid))
    bg=load('background');backgrounds={bg.number(t,0):t for t in bg.vector(bg.root,0)}
    # Use a surviving Castle arena with sufficient depth for every large model.
    used={stage.number(t,2) for t in stages.values() if 480000000<=stage.number(t,0)<486000000}
    candidates=[b for b in used if bg.number(backgrounds[b],2)>=4500 and bg.number(backgrounds[b],3)>=900]
    assert candidates,'No deep Castle arena'
    background=min(candidates);width,depth=[bg.number(backgrounds[background],f) for f in (2,3)]
    from tools.build.data.rogue_pool import pool
    encounters=pool(z,catalog,stats,load('ai'))
    encounters.sort(key=lambda e:(e['boss'],e['element'],e['model'],e['source']))
    variants=[]
    for index,e in enumerate(encounters):
        eid=e['source'];source=catalog[eid];element=e['element']
        filename=source['file'].removeprefix('assets/en/data/').removesuffix('.bin')
        d=load(filename);ed=ExactEditor(d);rows={d.number(t,0):ed.old(t) for t in d.vector(d.root,0)}
        donor=next(t for t in d.vector(d.root,0) if d.number(t,0)==eid)
        levels=[]
        for band,level in enumerate(LEVELS):
            row=list(min(stats[eid]['stats'],key=lambda r:abs((r[0]&65535)-level)))
            row[0]=(row[0]&0xffff0000)|level
            if e['boss']:
                row[0]=(4<<16)|level
                row[2]=(250000,900000,2200000)[band]
                row[4]=(2200,3900,5800)[band]
                row[5]=(650,1000,1500)[band]
                row[10:14]=[10000]*4
            levels.append(row)
        new=eid+99*(18000000+index*1000)
        while new in rows or new in catalog:new+=99
        payload=b''.join(struct.pack('<32I',*r) for r in levels)
        b=ed.builder;b.StartVector(128,len(levels),4);b.head-=len(payload);b.Bytes[b.head:b.head+len(payload)]=payload;vec=b.EndVector()
        rows[new]=ed.clone(donor,POINTERS,changes={0:(new,4)},refs={16:vec})
        e['id']=new
        variants.append(dict(id=new,source=eid,element=element,stats=levels,file=filename))
        publish(filename,d,ed,ed.clone(d.root,(0,),refs={0:ed.vector([rows[k] for k in sorted(rows)])}))
        for f in (9,12,15,16,21):e['spawn'].pop(str(f),None)
    defaults=[next(e for e in encounters if e['boss']==boss) for boss in (False,True)]
    ed=ExactEditor(stage);groups={stage.number(g,0):ed.old(g) for g in stage.vector(stage.root,1)}
    indices={stage.number(t,0):ed.old(t) for t in stage.vector(stage.root,2)}
    f32=lambda x:struct.unpack('<I',struct.pack('<f',x))[0]
    for pair in range(15):
        q=FIRST+pair;rows=[]
        for j in range(2):
            floor=pair*2+j+1;sid=q*100+j+1;boss=j==1;nodes=[]
            # Explicit nonzero mutable fields survive FlatBuffers default elision.
            count=1 if boss else 3*(1+(floor-1)//10)
            for spawn in range(count):
                values={int(k):(v,4) for k,v in defaults[boss]['spawn'].items()}
                for f in (1,8,10,14,17,18):
                    if f in values:values[f]=(values[f][0],1)
                values.update({0:(floor*100+spawn+1,4),2:(f32(width*(.64+(spawn%3)*.09)),4),4:(f32(depth*(.35+(spawn%3)*.15)),4),
                    7:(defaults[boss]['id'],4),13:(LEVELS[(floor-1)//10],4),14:(2 if boss else 1,1),17:(1,1)})
                if not boss:
                    # Three independent death-relay lanes: never more than 3 alive.
                    if spawn>=3:values[15]=(spawn-2,4)
                    if spawn+3<count:values[16]=(spawn+1,4)
                nodes.append(ed.table(values))
            donor=stages[485102402] if boss else mob_stage
            refs={9:ed.vector(nodes)}
            if not boss and count>3:refs[11]=ed.vector([ed.table({0:(k,4),1:(4,1)}) for k in range(1,count-2)])
            rows.append(ed.clone(donor,(9,11,12,13,24,25),changes={0:(sid,4),1:(q,4),2:(background,4),5:(1 if boss else 0,1),26:(floor,4)},
                refs=refs,remove=((11,) if boss or count==3 else ())+ (12,13,24,25)))
            indices[sid]=ed.table({0:(sid,4),1:(q,4)})
        groups[q]=ed.table({0:(q,4)},{1:ed.vector(rows)})
    publish('stage',stage,ed,ed.clone(stage.root,(1,2),refs={1:ed.vector([groups[k] for k in sorted(groups)]),2:ed.vector([indices[k] for k in sorted(indices)])}))
    # Quest presentation, event membership and native level descriptors.
    for name in ('event_quest_2','quest_level','quest'):
        d=load(name);ed=ExactEditor(d);old=d.vector(d.root,0)
        nodes={d.number(t,3 if name=='quest' else 0):ed.old(t) for t in old}
        if name=='event_quest_2':
            rows=[ed.table({0:(FIRST+i,4),1:(EVENT,4),2:(FIRST+i+1 if i%5!=4 else 0,4),5:(i//5+1,4)}) for i in range(15)]
            nodes[EVENT]=ed.table({0:(EVENT,4)},{1:ed.vector(rows)})
        else:
            donor=next(t for t in old if d.number(t,3 if name=='quest' else 0)==4856002)
            for i in range(15):
                q=FIRST+i;level=LEVELS[i//5]
                if name=='quest':
                    refs={6:ed.blob(encrypt(f'Floor :{i*2+1} ~ {i*2+2}')),23:ed.blob(encrypt(f'Slay the Castle\nEnemy Lv: {level}'))}
                    nodes[q]=ed.clone(donor,(6,7,8,9,10,19,23),changes={2:(i+1,4),3:(q,4),4:(9901,4),24:(i*2+1,4)},refs=refs)
                else:
                    children=[ed.clone(t,(10,11,13),changes={0:(q,4),6:(level,4),3:(1800,4),4:(2400,4),5:(3600,4)}) for t in d.vector(donor,1)]
                    nodes[q]=ed.clone(donor,(1,),changes={0:(q,4)},refs={1:ed.vector(children)})
        refs={0:ed.vector([nodes[k] for k in sorted(nodes)])}
        if name=='quest':
            index={d.number(t,0):ed.old(t) for t in d.vector(d.root,1)}
            section=ed.table({0:(1,4)},{1:ed.vector([nodes[FIRST+i] for i in range(15)])})
            index[9901]=ed.table({0:(9901,4)},{1:ed.vector([section])})
            refs[1]=ed.vector([index[k] for k in sorted(index)])
        publish(name,d,ed,ed.clone(d.root,tuple(d.fields(d.root)),refs=refs))
    d=load('event_quest_group');ed=ExactEditor(d);nodes={d.number(t,0):ed.old(t) for t in d.vector(d.root,0)}
    donor=next(t for t in d.vector(d.root,0) if d.number(t,0)==485601)
    children=[ed.clone(t,(2,3),changes={0:(EVENT,4)},refs={2:ed.blob(encrypt('1F Entrance' if i==0 else f'{i*10+1}F Teleport Gate'))}) for i,t in enumerate(d.vector(donor,1)[:3])]
    nodes[EVENT]=ed.table({0:(EVENT,4)},{1:ed.vector(children)})
    publish('event_quest_group',d,ed,ed.clone(d.root,(0,),refs={0:ed.vector([nodes[k] for k in sorted(nodes)])}))
    d=load('quest_appearance');ed=ExactEditor(d);nodes={d.number(t,0):ed.old(t) for t in d.vector(d.root,0)}
    for i in range(15):
        q=FIRST+i;values={0:(q*10+1,4),1:(q,4),2:(1,4)}
        prerequisite=(q-5 if i>=5 else 0) if i%5==4 else (q-1 if i else 0)
        if prerequisite:values.update({3:(1,1),4:(prerequisite,4),5:(1,4),6:(1,4)})
        nodes[q*10+1]=ed.table(values)
    publish('quest_appearance',d,ed,ed.clone(d.root,(0,),refs={0:ed.vector([nodes[k] for k in sorted(nodes)])}))
    d=load('event');ed=ExactEditor(d);rows=d.vector(d.root,0);donor=next(t for t in rows if d.number(t,0)==485601)
    refs={f:ed.blob(encrypt(s)) for f,s in [(2,'Slay the Castle'),(3,'images/event/9901/9901_banner.png'),(4,'images/event/9901/9901_banner.png'),(5,'images/event/9901/9901_name.png')]}
    new=ed.clone(donor,(2,3,4,5,11,14),changes={0:(EVENT,4),6:(21000,4),18:(3,1)},refs=refs)
    nodes={d.number(t,0):ed.old(t) for t in rows};assert EVENT not in nodes;nodes[EVENT]=new
    publish('event',d,ed,ed.clone(d.root,(0,),refs={0:ed.vector([nodes[k] for k in sorted(nodes)])}))
    # Bridge-only extension: never modify state.c's serialized legacy contract.
    legacy=(cfg.generated/'contract.h').read_text();plans=re.search(r'castle_plans\[\]=\{(.*?)\};',legacy,re.S)[1];quests=re.search(r'castle_quests\[\]=\{(.*?)\};',legacy,re.S)[1]
    (cfg.resources/'rogue_input/contract.h').write_text(legacy,encoding='utf8')
    plan_index=plans.count('{');extra=''.join(' {%u,%u,%u,%u,%u,%u},\n'%(FIRST+i,plan_index,i,FIRST+i+1 if i<14 else 0,i*2+1,i*2+2) for i in range(15))
    header='static const CastlePlan slay_plans[]={'+plans+' {%u,1,%u,15}};\n'%(EVENT,FIRST)
    header+='static const CastleQuest slay_quests[]={'+quests+extra+'};\n#define castle_plans slay_plans\n#define castle_quests slay_quests\n'
    (cfg.generated/'rogue_contract.h').write_text(header,encoding='utf8')
    # Fixed byte offsets are verified against the exact packaged stage buffer.
    d=load('stage');patches=[]
    for g in d.vector(d.root,1):
        if FIRST<=d.number(g,0)<FIRST+15:
            for t in d.vector(g,1):
                for p in d.vector(t,9):patches.append([d.number(t,26)-1,*[d.fields(p)[f] for f in (5,6,7,17)]])
    code=f'#define SLAY_STAGE_BYTES {len(d.raw)}u\n#define SLAY_ARENA_WIDTH {width}.0f\n'
    code+='static const unsigned slay_spawn_offsets[][5]={'+','.join('{'+','.join(map(str,r))+'}' for r in patches)+'};\n'
    code+='typedef struct {unsigned ai,mode,kind,id,element,boss;const char*name;} SlayEncounter;\n'
    code+='static const SlayEncounter slay_encounters[]={\n'
    code+=''.join('{%u,%u,%u,%u,%u,%u,%s},\n'%(e['ai'],e['mode'],e['spawn'].get('17',1),e['id'],e['element'],e['boss'],json.dumps(e['name'])) for e in encounters)+'};\n'
    code+='#define SLAY_ENCOUNTER_COUNT (sizeof(slay_encounters)/sizeof(*slay_encounters))\n'
    (cfg.generated/'rogue_encounters.h').write_text(code,encoding='utf8')
    assets=cfg.resources/'patched_ui/assets/en/images/event/9901';assets.mkdir(parents=True,exist_ok=True)
    banner=Image.open(ROOT/'src/assets/slay-the-castle/banner.png').convert('RGBA')
    assert banner.size==(680,320)
    for target,donor_path in [('9901_banner.png','assets/en/images/event/4856/4856_banner.png'),('9901_name.png','assets/en/images/event/4856/4856_name.png')]:
        import io
        size=Image.open(io.BytesIO(z.read(donor_path))).size
        fitted=ImageOps.contain(banner,size,Image.Resampling.LANCZOS)
        canvas=Image.new("RGBA",size,(0,0,0,0))
        canvas.alpha_composite(fitted,((size[0]-fitted.width)//2,min(size[1]-fitted.height,(size[1]-fitted.height)//2+38) if target=="9901_name.png" else (size[1]-fitted.height)//2))
        canvas.save(assets/target)
    report=dict(event=EVENT,quests=list(range(FIRST,FIRST+15)),levels=LEVELS,background=background,arena=[width,depth],encounters=encounters,variants=variants,patches=patches,runtime='NOT RUN')
    (cfg.reports/'rogue-content.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('Slay: 30 floors / 15 pairs /',len(variants),'original-element encounters; Regular priority 21000')

if __name__=='__main__':main()
