"""Read-only AI/source-stage census; risk signals are NOT runtime verdicts."""
import collections
import hashlib
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import text


def value(d, row, field):
    return d.scalars(row).get(field, (0, 0))[0]


def inspect(ai, group, aid, start):
    modes = {value(ai, r, 0): r for r in ai.vector(group, 2)}
    choices = [r for r in ai.vector(group, 3) if value(ai, r, 0) in (0, aid)]
    events = [r for r in ai.vector(group, 4) if value(ai, r, 53) in (0, aid)]
    seen, todo, applied = set(), [start], set()
    # Conservative closure: field14 can occur on forced-action rows too.
    # This is an over-approximation, not proof that every edge executes.
    while todo:
        mode = todo.pop()
        if mode in seen:
            continue
        seen.add(mode)
        for r in events:
            scope = value(ai, r, 1)
            if scope != 1 and not (scope == 2 and value(ai, r, 2) == mode):
                continue
            applied.add(r)
            target = value(ai, r, 14)
            if target and target not in seen:
                todo.append(target)
    flagged = {str(m): {str(f): value(ai, modes[m], f) for f in (6, 7)
                         if value(ai, modes[m], f)} for m in sorted(seen & modes.keys())}
    flagged = {m: f for m, f in flagged.items() if f}
    action_sets = {str(m): sorted({value(ai, r, 10) for r in choices
                    if value(ai, r, 1) == m and value(ai, r, 7) > 0}) for m in sorted(seen)}
    return dict(reachable_modes=sorted(seen), missing_modes=sorted(seen-modes.keys()),
        mode_flags_6_7=flagged, actions=action_sets,
        zero_or_single_action_modes=[int(m) for m, a in action_sets.items() if len(a) <= 1],
        action_kind_7_rows=[value(ai, r, 0) for r in sorted(applied) if value(ai, r, 4) == 7],
        event_rows=[{str(k): v for k, (v, _) in ai.scalars(r, (18, 45)).items()}
                    for r in sorted(applied)])


def main():
    cfg.analysis.mkdir(parents=True, exist_ok=True)
    catalog = {r['id']: r for r in json.loads((cfg.analysis/'enemy_catalog.json').read_text(encoding='utf8'))}
    with ZipFile(cfg.apk) as z:
        ai_raw = z.read('assets/en/data/ai.bin')
        stage_raw = z.read('assets/en/data/stage.bin')
        ai, stage = Data(ai_raw), Data(stage_raw)
        q = Data(z.read('assets/en/data/quest.bin'))
        quests = {q.number(t, 3): dict(title=text(q, t, 6), label=text(q, t, 7),
                     objective=text(q, t, 10), group=q.number(t, 0)) for t in q.vector(q.root, 0)}
        ev = Data(z.read('assets/en/data/event.bin'))
        events = {ev.number(r, 0): text(ev, r, 2) for r in ev.vector(ev.root, 0)}
        eq = Data(z.read('assets/en/data/event_quest_2.bin'))
        for g in eq.vector(eq.root, 0):
            eid = eq.number(g, 0)
            for r in eq.vector(g, 1):
                quests.setdefault(eq.number(r, 0), {}).update(event=eid, event_title=events.get(eid))
    headers = {value(ai, r, 0): r for r in ai.vector(ai.root, 0)}
    groups = {value(ai, r, 0): r for r in ai.vector(ai.root, 1)}
    profiles = {}
    stage_index = {}
    for g in stage.vector(stage.root, 1):
        for t in stage.vector(g, 1):
            sid, qid = stage.number(t, 0), stage.number(t, 1)
            extras = {str(f): len(stage.vector(t, f)) for f in (12, 13)
                      if stage.vector(t, f)}
            for s in stage.vector(t, 9):
                if value(stage, s, 1) != 1:
                    continue
                enemy, aid, mode = (stage.number(s, f) for f in (7, 5, 6))
                e = catalog.get(enemy)
                if e is None:
                    continue
                key = (e['model'], aid, mode)
                p = profiles.setdefault(key, dict(model=e['model'], ai=aid, start_mode=mode, sources=[]))
                row = dict(stage=sid, enemy=enemy, name=e['name'], quest=qid,
                           quest_metadata=quests.get(qid), auxiliary_vectors=extras,
                           spawn_type=value(stage, s, 8))
                if row not in p['sources']:
                    p['sources'].append(row)
                stage_index.setdefault(sid, []).append((key, row))
    cache = {}
    for (_, aid, mode), p in profiles.items():
        if aid not in headers:
            p['graph'] = {'missing_header': True}
            continue
        gid = value(ai, headers[aid], 1)
        p['group'] = gid
        if gid not in groups:
            p['graph'] = {'missing_group': True}
            continue
        if (aid, mode) not in cache:
            cache[aid, mode] = inspect(ai, groups[gid], aid, mode)
        p['graph'] = cache[aid, mode]
    families = []
    for model in sorted({k[0] for k in profiles}):
        ps = [p for p in profiles.values() if p['model'] == model]
        families.append(dict(model=model, names=sorted({s['name'] for p in ps for s in p['sources']}),
            ai_ids=sorted({p['ai'] for p in ps}), profile_count=len(ps),
            flagged_profiles=sum(bool(p['graph'].get('mode_flags_6_7')) for p in ps),
            terminal_signal_profiles=sum(bool(p['graph'].get('action_kind_7_rows')) for p in ps)))
    castle = []
    path = cfg.resources/'encounter_audit.json'
    if path.exists():
        live = Data((cfg.resources/'patched_assets/stage.bin').read_bytes())
        live_ai = {(live.number(g,0),live.number(t,26),live.number(s,7)):
                   (live.number(s,5),live.number(s,6)) for g in live.vector(live.root,1)
                   for t in live.vector(g,1) for s in live.vector(t,9)}
        for encounter in json.loads(path.read_text(encoding='utf8')):
            if not encounter['boss']:
                continue
            for e in encounter['enemies']:
                donors = [(key,row) for key,row in stage_index.get(e['template_stage'],[])
                          if key[0] == e['model']]
                # Same exact enemy preferred, matching encounters.py. Distinct
                # donor AI within one scene stays visible as ambiguity.
                exact = [(k,r) for k,r in donors if r['enemy'] == e['source_id']]
                selected = exact or donors
                castle.append(dict(event=encounter['event'], quest=encounter['quest'],
                    floor=encounter['floor'], enemy=e['id'], name=e['name'], model=e['model'],
                    donor_stage=e['template_stage'], donor_enemy_mismatch=not bool(exact),
                    live_ai=live_ai.get((encounter['quest'],encounter['floor'],e['id'])),
                    donor_profiles=[dict(ai=k[1],mode=k[2],enemy=r['enemy'],name=r['name'],
                        metadata=r['quest_metadata'],graph=profiles[k]['graph']) for k,r in selected]))
    summary = dict(headers=len(headers), groups=len(groups), models=len(families), profiles=len(profiles),
        models_with_multiple_ai_ids=sum(len(f['ai_ids'])>1 for f in families),
        models_with_multiple_profiles=sum(f['profile_count']>1 for f in families),
        profiles_with_flags=sum(bool(p['graph'].get('mode_flags_6_7')) for p in profiles.values()),
        profiles_with_kind7=sum(bool(p['graph'].get('action_kind_7_rows')) for p in profiles.values()),
        castle_boss_spawns=len(castle), castle_cross_enemy_donors=sum(c['donor_enemy_mismatch'] for c in castle))
    report = dict(summary=summary, ai_sha256=hashlib.sha256(ai_raw).hexdigest(),
        stage_sha256=hashlib.sha256(stage_raw).hexdigest(),
        caveat='Conservative static reachability; fields 6/7 and action kind 7 have unconfirmed semantics; no runtime verdict.',
        families=families, profiles=list(profiles.values()), castle=castle)
    (cfg.analysis/'boss_ai_inventory.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    lines=['# AI 配置家族索引（静态普查）','',
        '由 `python -m tools.analysis.boss_ai_inventory` 生成，包含普通敌人和 Boss 共用模型；风险信号不是不可用判决。', '',
        '| 模型 | 名称示例 | AI ID 数 | 初始配置数 | 可达字段 6/7 非零配置数 | 可达动作类型 7 配置数 |',
        '| --- | --- | --- | --- | --- | --- |']
    for f in families:
        lines.append('| {} | {} | {} | {} | {} | {} |'.format(f['model'],
            ', '.join(f['names'][:3]).replace('|','/'),len(f['ai_ids']),f['profile_count'],
            f['flagged_profiles'],f['terminal_signal_profiles']))
    lines += ['', '## 当前 Castle 的优先复核来源', '',
        '以下是 donor 风险信号。R12 私有 AI 行已替换，不能把其旧来源信号当成当前 AI 的检测结果。无信号也不等于安全。', '',
        '| 活动 / 层 | 当前敌人 | 来源场景 | donor AI / 模式 | 当前 AI / 模式 | 复核理由 |',
        '| --- | --- | --- | --- | --- | --- |']
    reported = {(210000106,29),(205000119,78),(124000114,111),(127000105,17),(119000122,72)}
    for c in castle:
        for p in c['donor_profiles']:
            reasons = []
            graph = p['graph']
            objective = (p['metadata'] or {}).get('objective', '')
            if objective in ('Survive until the end of time','Knock down Enemies In Time'):
                reasons.append(objective)
            if graph.get('mode_flags_6_7'):
                reasons.append('模式字段6/7非零')
            if graph.get('action_kind_7_rows'):
                reasons.append('动作类型7')
            if (p['ai'],p['mode']) in reported:
                reasons.append('与已报告问题配置相同')
            if not reasons:
                continue
            lines.append('| {} / {} | {} | {} | {} / {} | {} | {} |'.format(
                c['event'],c['floor'],c['name'],c['donor_stage'],p['ai'],p['mode'],
                ' / '.join(map(str,c['live_ai'])) if c['live_ai'] else '?', '; '.join(reasons)))
    (cfg.analysis/'boss_ai_families.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    main()
