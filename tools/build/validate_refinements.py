"""Check section hints, matched floor-65 data and Castle-only HP clone scope."""
import json
import struct
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.castle_refinements import prerequisites


def main():
    out=cfg.resources/'patched_assets'
    contract=json.loads((cfg.resources/'normalized_contract.json').read_text())
    expected=prerequisites(contract)
    d=Data((out/'quest_appearance.bin').read_bytes())
    rows={d.number(t,1):t for t in d.vector(d.root,0) if d.number(t,2)==1}
    for key,previous in expected.items():
        row=rows[key]
        assert d.number(row,4)==previous
        if previous:assert d.number(row,6)==1 and d.number(row,3,byte=True)==1
        else:assert not ({3,4,5,6}&d.fields(row).keys())
    assert expected[4856044]==4856036  # 81F requires 80F, not 96-99F.
    change=json.loads((cfg.resources/'castle_refinements.json').read_text())
    s=Data((out/'stage.bin').read_bytes())
    stages={s.number(t,0):t for g in s.vector(s.root,1) for t in s.vector(g,1)}
    target=s.vector(stages[485602902],9)[0]
    assert [s.number(target,f) for f in (5,6,7,9)]==[301000123,39,3010067,4703015]
    assert all(s.number(n,7)!=993013912 for t in stages.values() for n in s.vector(t,9))
    hp=json.loads((cfg.resources/'boss_hp_audit.json').read_text())
    variants=json.loads((cfg.resources/'enemy_variants.json').read_text())
    caches={}
    with ZipFile(cfg.apk) as z:
        for v in variants:
            if 'hp_clone_of' not in v: continue
            filename=v['file'];path=out/filename.removeprefix('assets/en/data/')
            if filename not in caches:
                raw=z.read(filename);d=Data(path.read_bytes());orig=Data(raw)
                assert d.raw.endswith(raw)
                tables={d.number(t,0):t for t in d.vector(d.root,0)}
                shift=len(d.raw)-len(raw)
                assert all(tables[orig.number(t,0)]==shift+t for t in orig.vector(orig.root,0))
                caches[filename]=(d,tables)
            d,tables=caches[filename]
            old,new=tables[v['hp_clone_of']],tables[v['id']]
            def rows(t):
                p=d.target(t,16)
                return [list(struct.unpack_from('<32I',d.raw,p+4+i*128)) for i in range(d.u32(p))]
            a,b=rows(old),rows(new)
            assert len(a)==len(b) and b==v['stats']
            assert all(0<y[2]<=x[2] and x[:2]+x[3:]==y[:2]+y[3:] for x,y in zip(a,b))
            assert d.number(old,3)==d.number(new,3)
            assert d.number(old,5,byte=True)==d.number(new,5,byte=True)
            assert (v['id']-v['source_id'])%99==0
    affected={(r['quest'],r['floor'],r['spawn_index']):r for r in hp['rows']}
    seen=set();private={v['id'] for v in variants if 'hp_clone_of' in v}
    for g in s.vector(s.root,1):
        for t in s.vector(g,1):
            for i,n in enumerate(s.vector(t,9)):
                key=(s.number(g,0),s.number(t,26),i)
                if key in affected:
                    r=affected[key]
                    from tools.build.data.boss_r21 import REPLACEMENTS, TARGETS
                    expected_id=r['after_id']
                    from tools.build.data.boss_arena import STAGE, ENEMY, OLD_ENEMY
                    if s.number(t,0)==STAGE:
                        assert i==0 and expected_id==OLD_ENEMY
                        expected_id=ENEMY
                    if expected_id in REPLACEMENTS:
                        assert (s.number(t,0),i) in TARGETS
                        expected_id=REPLACEMENTS[expected_id]
                    assert s.number(n,7)==expected_id;seen.add(key)
                    assert all(v<=r['ceiling'] for _,v in r['hp_table_after'])
                elif s.number(n,7) in private:raise AssertionError(('HP clone leaked outside Boss scope',key))
    assert seen==set(affected) and hp['boss_floors']==240
    row=next(r for r in hp['rows'] if r['event']==485601 and r['floor']==79)
    assert row['nearest_hp_after']==23023047 and row['nearest_hp_before']==210526510
    assert row['after_id']==2220025 and row['existing_enemy_fallback']
    assert all(s.number(n,7)!=900000043 for t in stages.values() for n in s.vector(t,9))
    report=dict(status='PASS',section_hints=len(expected),floor65_paired_source=470402201,
                boss_floors=hp['boss_floors'],boss_spawns=hp['boss_spawns'],
                original_enemy_graphs='byte-preserved',non_hp_stats='HP variants unchanged; Ebony fallback uses original profile 2220025',
                scope='Castle Boss spawns only',runtime='NOT RUN; phone acceptance pending')
    (cfg.reports/'refinements_validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report))


if __name__=='__main__':
    main()
