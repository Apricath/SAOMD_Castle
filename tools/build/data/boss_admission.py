"""Audit every live Castle Boss; replace risky donors with complete solo spawns.

Static admission is deliberately conservative, not a claim of device approval.
Banner-specific identities and previous targeted fixes are explicitly retained.
"""
import hashlib
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor
from tools.build.data.encounters import BANNER, NORMAL, WEAPON
from tools.build.data.boss_ai import TARGETS
from tools.build.data.boss_hp import hp_ceiling
from tools.analysis.boss_ai_inventory import inspect


def main():
    out = cfg.resources / 'patched_assets'
    catalog = {r['id']: r for r in json.loads((cfg.analysis/'enemy_catalog.json').read_text())}
    stats = {r['id']: r for r in json.loads((cfg.analysis/'enemy_stats.json').read_text())}
    audit = json.loads((cfg.resources/'encounter_audit.json').read_text())
    contract = json.loads((cfg.resources/'normalized_contract.json').read_text())
    infos = {q['quest_key']: q['info'].replace('Thurst','Thrust') for e in contract for q in e['segments']}
    with ZipFile(cfg.apk) as z:
        original = Data(z.read('assets/en/data/stage.bin'))
        quests = Data(z.read('assets/en/data/quest.bin'))
    from tools.build.data.crypto import text
    objectives = {quests.number(t,3): text(quests,t,10) for t in quests.vector(quests.root,0)}
    stage = Data((out/'stage.bin').read_bytes())
    ai = Data((out/'ai.bin').read_bytes())
    headers = {ai.number(t,0):t for t in ai.vector(ai.root,0)}
    groups = {ai.number(t,0):t for t in ai.vector(ai.root,1)}
    source_stages = {original.number(t,0):t for g in original.vector(original.root,1) for t in original.vector(g,1)}
    cache = {}
    def graph(aid,mode):
        key=(aid,mode)
        if key not in cache:
            cache[key] = inspect(ai,groups[ai.number(headers[aid],1)],aid,mode) if aid in headers else None
        return cache[key]
    def graph_risks(g):
        if not g:return ['missing_ai']
        reasons=[]
        if g['missing_modes']:reasons.append('missing_mode')
        if g['mode_flags_6_7']:reasons.append('mode_flags_6_7')
        if g['action_kind_7_rows']:reasons.append('special_end_action')
        if any(r.get('53') and r.get('4') in (15,23) for r in g['event_rows']):reasons.append('special_event_operation')
        return reasons
    candidates=[]
    for c in json.loads((cfg.analysis/'encounter_candidates.json').read_text()):
        s=c['spawn'];t=source_stages[c['stage']];enemy=catalog[c['enemy']];rows=stats[c['enemy']]['stats']
        if enemy['model'] in NORMAL or enemy['fields'].get('30',0)!=0 or not rows or min(r[0]>>16 for r in rows)<4:continue
        if stats[c['enemy']]['buffs']:continue
        if len([p for p in original.vector(t,9) if original.number(p,1,byte=True)==1])!=1:continue
        if any(original.number(s,f) for f in (12,15,16,21)) or any(original.vector(t,f) for f in (11,12,13)):continue
        if objectives.get(c['stage']//100) not in ('Defeat All Enemies','Defeat Boss'):continue
        aid,mode=original.number(s,5),original.number(s,6);g=graph(aid,mode)
        if graph_risks(g) or len(g['reachable_modes'])>2 or any(len(v)<2 for v in g['actions'].values()):continue
        if any(r.get('4') not in (1,2) for r in g['event_rows']):continue
        candidates.append(c)
    assert candidates
    lookup={(r['quest'],r['floor']):r for r in audit if r['boss']}
    untouched=[(stage.number(t,0),[stage.scalars(s) for s in stage.vector(t,9)])
               for g in stage.vector(stage.root,1) for t in stage.vector(g,1)
               if (stage.number(t,1),stage.number(t,26)) not in lookup]
    untouched_hash=hashlib.sha256(json.dumps(untouched,sort_keys=True).encode()).hexdigest()
    ed=ExactEditor(stage);new_groups=[];report=[];replacements=0
    for group in stage.vector(stage.root,1):
        new_rows=[]
        for t in stage.vector(group,1):
            row=lookup.get((stage.number(t,1),stage.number(t,26)))
            if not row:new_rows.append(ed.old(t));continue
            sid=stage.number(t,0);nodes=[];changed=False
            for s,enemy in zip(stage.vector(t,9),row['enemies']):
                aid,mode=stage.number(s,5),stage.number(s,6);reasons=graph_risks(graph(aid,mode))
                if stage.number(s,12,byte=True):reasons.append('special_spawn_field12')
                if enemy['model']==20600:reasons.append('reported_sinon_disappearance')
                if (aid,mode) in ((210000106,29),(205000119,78),(124000114,111),(127000105,17)):
                    reasons.append('reported_unstable_donor_family')
                donor=source_stages[enemy['template_stage']]
                if aid<990000000 and objectives.get(enemy['template_stage']//100) in ('Survive until the end of time','Knock down Enemies In Time'):
                    reasons.append('survival_or_timed_donor')
                if aid<990000000 and len([p for p in original.vector(donor,9) if original.number(p,1,byte=True)==1])>1:
                    reasons.append('multi_enemy_donor')
                entry=dict(event=row['event'],floor=row['floor'],stage=sid,enemy=enemy['id'],ai=aid,mode=mode,reasons=reasons,
                           outcome='retained_no_static_signal',runtime='pending')
                protected=(row['event'] in BANNER and row['floor'] in (60,100)) or sid in TARGETS or sid==485602902 or (row['event']==485601 and row['floor']==80)
                if not reasons or protected:
                    if reasons:entry['outcome']='retained_explicit_identity_or_targeted_fix_review_needed'
                    nodes.append(ed.old(s));report.append(entry);continue
                weak=[w for w in WEAPON if w in ' '.join(x for x in infos[row['quest']].splitlines() if 'Better for' in x)]
                possible=[c for c in candidates if c['element']==enemy['element']
                          and all(all(r[WEAPON[w]]>10000 for w in weak) for r in stats[c['enemy']]['stats'])
                          and all(r[2]<=hp_ceiling(row['level'],len(row['enemies'])) for r in stats[c['enemy']]['stats'])]
                if not possible:
                    entry['outcome']='no_compatible_solo_candidate_review_needed';nodes.append(ed.old(s));report.append(entry);continue
                def score(c):
                    rows=stats[c['enemy']]['stats']
                    return (min(abs((r[0]&65535)-row['level']) for r in rows),c['stage'])
                c=min(possible,key=score);p=c['spawn'];values=original.scalars(p)
                # Entire matched original spawn, only Castle identity/placement/level.
                old=stage.scalars(s)
                for f in (0,1,2,3,4,13,14):
                    if f in old:values[f]=old[f]
                nodes.append(ed.table(values));changed=True;replacements+=1
                st=stats[c['enemy']]['stats'];e=catalog[c['enemy']]
                entry.update(outcome='replaced_with_original_solo_encounter',replacement=c['enemy'],donor_stage=c['stage'],
                             new_ai=original.number(p,5),new_mode=original.number(p,6))
                enemy.update(id=e['id'],source_id=e['id'],name=e['name'],model=e['model'],element=c['element'],template_stage=c['stage'],
                             hp_bars=min(st,key=lambda r:abs((r[0]&65535)-row['level']))[0]>>16,weapon_multipliers=st[0][10:14])
                report.append(entry)
            new_rows.append(ed.clone(t,(9,),refs={9:ed.vector(nodes)}) if changed else ed.old(t))
        new_groups.append(ed.clone(group,(1,),refs={1:ed.vector(new_rows)}))
    assert {r['stage'] for r in report if 'reported_sinon_disappearance' in r['reasons'] and 'replacement' in r}=={480300302,485300302}
    (out/'stage.bin').write_bytes(ed.finish(ed.clone(stage.root,(1,2),refs={1:ed.vector(new_groups)})))
    (cfg.resources/'encounter_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
    result=dict(boss_spawns=len(report),replacements=replacements,solo_candidates=len(candidates),rows=report,
                non_boss_spawn_sha256=untouched_hash,runtime='NOT RUN')
    (cfg.resources/'boss_admission.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print({k:v for k,v in result.items() if k!='rows'})


if __name__=='__main__':main()
