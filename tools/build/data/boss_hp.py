"""Castle-only HP ceilings; retain every non-HP stat and every original enemy."""
import copy
import json
import struct
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor


def hp_ceiling(level, count=1):
    assert level > 0 and count > 0
    return max(1, 45000000 * level * level // (110 * 110 * count))


def balanced_rows(rows, level, count, aggressive=False):
    result = copy.deepcopy(rows)
    ceiling = hp_ceiling(level, count)
    for r in result:
        r[2] = max(1, min(r[2] // 5 if aggressive else r[2], ceiling))
    return result


def main():
    out=cfg.resources/'patched_assets'
    catalog={e['id']:e for e in json.loads((cfg.analysis/'enemy_catalog.json').read_text())}
    stats={e['id']:e['stats'] for e in json.loads((cfg.analysis/'enemy_stats.json').read_text())}
    variants=json.loads((cfg.resources/'enemy_variants.json').read_text())
    for e in variants: catalog[e['id']]=e;stats[e['id']]=e['stats']
    audit=json.loads((cfg.resources/'encounter_audit.json').read_text())
    used=set(catalog);cache={};additions=[];report=[];assignments={}
    for a in audit:
        if not a['boss']: continue
        for index,e in enumerate(a['enemies']):
            before=e['id'];level=a['level'];count=len(a['enemies'])
            # Explicit user target applies to this high-HP encounter family.
            aggressive=e['source_id']==2220028
            old=stats[before];new=balanced_rows(old,level,count,aggressive)
            key=(before,level,count,aggressive)
            replacement=before
            fallback = e['source_id']==2220028
            if fallback:
                # R14 loading crashes correlate with the new HP-only ID.
                # Use an existing same-model, same-element original record.
                replacement=2220025
                new=copy.deepcopy(stats[replacement])
                assert catalog[replacement]['model']==e['model']
                assert catalog[replacement]['fields']['5']==e['element']
                assert all(r[2]<=hp_ceiling(level,count) for r in new)
            elif old!=new:
                if key not in cache:
                    replacement=900000000+(before-900000000)%99
                    while replacement in used: replacement+=99
                    assert replacement < 2147483647
                    used.add(replacement);cache[key]=replacement
                    variant=copy.deepcopy(catalog[before])
                    variant.update(id=replacement,source_id=e['source_id'],stats=new,hp_clone_of=before)
                    variant['fields']['0']=replacement
                    additions.append(variant)
                replacement=cache[key]
            near=min(old,key=lambda r:abs((r[0]&65535)-level))
            after_near=min(new,key=lambda r:abs((r[0]&65535)-level))
            report.append(dict(event=a['event'],quest=a['quest'],floor=a['floor'],level=level,
                enemy_name=e['name'],source_id=e['source_id'],before_id=before,after_id=replacement,
                model=e['model'],spawn_index=index,simultaneous_bosses=count,
                ceiling=hp_ceiling(level,count),scale='existing original enemy' if fallback else 'ceiling only',
                nearest_table_level=near[0]&65535,nearest_hp_before=near[2],nearest_hp_after=after_near[2],
                existing_enemy_fallback=fallback,
                hp_table_before=[[r[0]&65535,r[2]] for r in old],
                hp_table_after=[[r[0]&65535,r[2]] for r in new],
                changed=old!=new))
            assignments[a['quest'],a['floor'],index]=(before,replacement)
            e.update(id=replacement,hp_ceiling=hp_ceiling(level,count))
            if fallback:
                e.update(source_id=replacement,stats_source='existing original enemy 2220025')
    with ZipFile(cfg.apk) as z:
        for filename in sorted({e['file'] for e in additions}):
            path=out/filename.removeprefix('assets/en/data/')
            d=Data(path.read_bytes() if path.exists() else z.read(filename));ed=ExactEditor(d)
            existing={d.number(t,0):t for t in d.vector(d.root,0)}
            nodes={k:ed.old(t) for k,t in existing.items()}
            for e in [r for r in additions if r['file']==filename]:
                raw=b''.join(struct.pack('<32I',*r) for r in e['stats'])
                ed.builder.StartVector(128,len(e['stats']),4)
                ed.builder.head-=len(raw);ed.builder.Bytes[ed.builder.head:ed.builder.head+len(raw)]=raw
                vector=ed.builder.EndVector()
                nodes[e['id']]=ed.clone(existing[e['hp_clone_of']],(1,2,4,8,14,16,24,31,34),
                                       changes={0:(e['id'],4)},refs={16:vector})
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(ed.finish(ed.clone(d.root,(0,),refs={0:ed.vector([nodes[k] for k in sorted(nodes)])})))
    d=Data((out/'stage.bin').read_bytes());raw=bytearray(d.raw);seen=set()
    for g in d.vector(d.root,1):
        for t in d.vector(g,1):
            for i,s in enumerate(d.vector(t,9)):
                key=(d.number(g,0),d.number(t,26),i)
                if key not in assignments:continue
                before,after=assignments[key];assert d.number(s,7)==before
                struct.pack_into('<I',raw,d.fields(s)[7],after);seen.add(key)
    assert seen==set(assignments)
    (out/'stage.bin').write_bytes(raw)
    (cfg.resources/'enemy_variants.json').write_text(json.dumps(variants+additions,indent=2),encoding='utf8')
    (cfg.resources/'encounter_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
    result=dict(policy='45M*(level/110)^2 / simultaneous Boss count for HP variants; Ebony Knight uses existing enemy 2220025',
                hp_semantics='table HP, not a measured in-game effective HP; native interpolation/passive multipliers not proven',
                boss_floors=sum(a['boss'] for a in audit),boss_spawns=len(report),
                changed_spawns=sum(r['changed'] for r in report),private_enemies=len(additions),rows=report)
    (cfg.resources/'boss_hp_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print({k:v for k,v in result.items() if k!='rows'})


if __name__=='__main__':main()
