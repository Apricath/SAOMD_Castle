"""Retain section hints; use a matched original encounter for the R14 floor-65 fix."""
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor


def prerequisites(contract):
    result = {}
    for event in contract:
        ends = sorted((q['section'], q['quest_key']) for q in event['segments'] if not q['next_quest_key'])
        assert len(ends) == 5
        previous = 0
        for _, key in ends:
            result[key] = previous
            previous = key
    return result


def unlock_hints(raw, contract):
    d = Data(raw)
    ed = ExactEditor(d)
    required = prerequisites(contract)
    rows, seen = [], set()
    for t in d.vector(d.root, 0):
        key = d.number(t, 1)
        if key not in required or d.number(t, 2) != 1:
            rows.append(ed.old(t))
            continue
        seen.add(key)
        if required[key]:
            rows.append(ed.clone(t, changes={3:(1,1),4:(required[key],4),5:(1,4),6:(1,4)}))
        else:
            rows.append(ed.clone(t, remove=(3,4,5,6)))
    assert seen == set(required)
    return ed.finish(ed.clone(d.root, (0,), refs={0:ed.vector(rows)}))


def main():
    out = cfg.resources/'patched_assets'
    contract = json.loads((cfg.resources/'normalized_contract.json').read_text())
    with ZipFile(cfg.apk) as z:
        (out/'quest_appearance.bin').write_bytes(unlock_hints(z.read('assets/en/data/quest_appearance.bin'), contract))
        original = Data(z.read('assets/en/data/stage.bin'))
    donor_stage = next(t for g in original.vector(original.root,1) for t in original.vector(g,1)
                       if original.number(t,0)==470402201)
    donor = original.vector(donor_stage,9)[0]
    current = Data((out/'stage.bin').read_bytes())
    ed = ExactEditor(current)
    # Source record is entirely scalar, so a structural clone does not need
    # cross-buffer pointer fixups. Do not mix survival-event auxiliary IDs.
    values = original.scalars(donor)
    groups=[]; found=0
    for g in current.vector(current.root,1):
        rows=[]
        for t in current.vector(g,1):
            if current.number(t,0)!=485602902:
                rows.append(ed.old(t)); continue
            old=current.vector(t,9)[0]
            changed=dict(values)
            for f in (0,1,2,4,13,14,17,18):
                if f in current.fields(old): changed[f]=current.scalars(old)[f]
            spawn=ed.table(changed)
            rows.append(ed.clone(t,(9,),refs={9:ed.vector([spawn])}));found+=1
        groups.append(ed.clone(g,(1,),refs={1:ed.vector(rows)}))
    assert found==1
    (out/'stage.bin').write_bytes(ed.finish(ed.clone(current.root,(1,2),refs={1:ed.vector(groups)})))
    audit_path=cfg.resources/'encounter_audit.json'
    audit=json.loads(audit_path.read_text())
    row=next(r for r in audit if r['event']==485601 and r['floor']==65)
    row['enemies'][0].update(id=3010067,source_id=3010067,template_stage=470402201,
                            ai_override=301000123,mode_override=39,ai_source_stage=470402201)
    audit_path.write_text(json.dumps(audit,indent=2),encoding='utf8')
    report=dict(section_hints=len(prerequisites(contract)),stage=485602902,enemy=3010067,
                new_hp=1947505,new_ai=[301000123,39],ai_source_stage=470402201,
                source_spawn_auxiliary_id=4703015,removed_survival_auxiliary_id=9007101,
                scope='complete matched ordinary encounter; R13 private enemy removed',
                crash_causality='candidate mitigation; uploaded native crash file was empty')
    (cfg.resources/'castle_refinements.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report))


if __name__=='__main__':
    main()
