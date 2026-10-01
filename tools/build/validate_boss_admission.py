"""Verify complete original solo donors, immutable non-Boss scope and coverage."""
import hashlib
import json
from collections import Counter
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data


def main():
    report=json.loads((cfg.resources/'boss_admission.json').read_text())
    audit=json.loads((cfg.resources/'encounter_audit.json').read_text())
    lookup={(r['quest'],r['floor']) for r in audit if r['boss']}
    d=Data((cfg.resources/'patched_assets/stage.bin').read_bytes())
    stages={d.number(t,0):t for g in d.vector(d.root,1) for t in d.vector(g,1)}
    untouched=[(d.number(t,0),[d.scalars(s) for s in d.vector(t,9)])
               for t in stages.values() if (d.number(t,1),d.number(t,26)) not in lookup]
    assert hashlib.sha256(json.dumps(untouched,sort_keys=True).encode()).hexdigest()==report['non_boss_spawn_sha256']
    live=Counter({sid:len(d.vector(t,9)) for sid,t in stages.items() if (d.number(t,1),d.number(t,26)) in lookup})
    assert Counter(r['stage'] for r in report['rows'])==live
    with ZipFile(cfg.apk) as z:original=Data(z.read('assets/en/data/stage.bin'))
    donors={original.number(t,0):t for g in original.vector(original.root,1) for t in original.vector(g,1)}
    checked=0
    for r in report['rows']:
        if 'replacement' not in r:continue
        checked+=1
        source=[s for s in original.vector(donors[r['donor_stage']],9) if original.number(s,1,byte=True)==1]
        assert len(source)==1
        target=[s for s in d.vector(stages[r['stage']],9) if d.number(s,7)==r['replacement']]
        assert len(target)==1
        a,b=original.scalars(source[0]),d.scalars(target[0])
        mutable={0,1,2,3,4,13,14}
        assert {f:v for f,v in a.items() if f not in mutable}=={f:v for f,v in b.items() if f not in mutable},r
        assert all(not original.number(source[0],f) for f in (12,15,16,21))
        assert all(not original.vector(donors[r['donor_stage']],f) for f in (11,12,13))
    assert checked==report['replacements']==79
    result=dict(status='PASS',boss_spawns=sum(live.values()),matched_original_solo_replacements=checked,
                unchanged_non_boss_spawns='PASS',outcomes=dict(Counter(r['outcome'] for r in report['rows'])),
                runtime='NOT RUN; all phone acceptance pending')
    (cfg.reports/'boss_admission_validation.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result))


if __name__=='__main__':main()
