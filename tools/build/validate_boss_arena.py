"""Validate final arena donor, unchanged stages, ordinary AI and known exclusions."""
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.boss_arena import (
    STAGE, ENEMY, AI, MODE, DONOR, BACKGROUND, PLACEMENT_FIELDS, stages, assert_arena_pair)
from tools.build.data.boss_hp import hp_ceiling
from tools.build.data.crypto import text
from tools.analysis.boss_ai_inventory import inspect


def main():
    out = cfg.resources / 'patched_assets'
    old = Data((cfg.resources / 'boss_arena_input_stage.bin').read_bytes())
    d = Data((out / 'stage.bin').read_bytes())
    a, b = stages(old), stages(d)
    shift = len(d.raw) - len(old.raw)
    assert d.raw[shift:] == old.raw and set(a) == set(b)
    assert all(b[sid] == pos + shift for sid, pos in a.items() if sid != STAGE)
    # The only rewritten stage retains all non-spawn scalars and pointers.
    pointers = (9, 11, 12, 13)
    assert old.scalars(a[STAGE], pointers) == d.scalars(b[STAGE], pointers)
    for f in (11, 12, 13):
        assert not old.vector(a[STAGE], f) and not d.vector(b[STAGE], f)
    assert len(d.vector(b[STAGE], 9)) == 1
    s = d.vector(b[STAGE], 9)[0]
    assert tuple(d.number(s, f) for f in (7, 5, 6)) == (ENEMY, AI, MODE)
    with ZipFile(cfg.apk) as z:
        source = Data(z.read('assets/en/data/stage.bin'))
        bg = Data(z.read('assets/en/data/background.bin'))
        quests = Data(z.read('assets/en/data/quest.bin'))
    donor = stages(source)[DONOR]
    p = source.vector(donor, 9)[0]
    x, y = source.scalars(p), d.scalars(s)
    assert {f:v for f,v in x.items() if f not in PLACEMENT_FIELDS} == {
        f:v for f,v in y.items() if f not in PLACEMENT_FIELDS}
    previous = old.scalars(old.vector(a[STAGE], 9)[0])
    assert {f:v for f,v in y.items() if f in PLACEMENT_FIELDS} == {
        f:v for f,v in previous.items() if f in PLACEMENT_FIELDS}
    assert all(not d.number(s, f) for f in (12, 15, 16, 21))
    q = next(t for t in quests.vector(quests.root, 0) if quests.number(t, 3) == DONOR // 100)
    assert text(quests, q, 10) in ('Defeat All Enemies', 'Defeat Boss')
    backgrounds = {bg.number(t, 0): t for t in bg.vector(bg.root, 0)}
    dims = lambda bid: [bg.number(backgrounds[bid], f) for f in (2, 3)]
    assert dims(source.number(donor, 2)) == [4500, 480]
    assert dims(BACKGROUND) == [4500, 500]
    stats = {e['id']: e for e in json.loads((cfg.analysis / 'enemy_stats.json').read_text())}
    assert not stats[ENEMY]['buffs']
    assert all(0 < r[2] <= hp_ceiling(d.number(s, 13)) for r in stats[ENEMY]['stats'])
    assert all(r[10:14] == [10000]*4 for r in stats[ENEMY]['stats'])
    ai = Data((out / 'ai.bin').read_bytes())
    headers = {ai.number(t,0):t for t in ai.vector(ai.root,0)}
    groups = {ai.number(t,0):t for t in ai.vector(ai.root,1)}
    graph = inspect(ai, groups[ai.number(headers[AI],1)], AI, MODE)
    assert graph['reachable_modes'] == [1,34]
    assert all(not graph[k] for k in ('missing_modes','mode_flags_6_7','action_kind_7_rows','zero_or_single_action_modes'))
    assert all(r.get('4') in (1,2) and not r.get('53') for r in graph['event_rows'])
    catalog = {e['id']: e for e in json.loads((cfg.analysis / 'enemy_catalog.json').read_text())}
    catalog.update({e['id']:e for e in json.loads((cfg.resources / 'enemy_variants.json').read_text())})
    castle_floors = {(r['quest'],r['floor']) for r in json.loads((cfg.resources / 'encounter_audit.json').read_text())}
    checked = 0
    for t in b.values():
        if (d.number(t,1),d.number(t,26)) not in castle_floors:
            continue
        for spawn in d.vector(t,9):
            assert_arena_pair(catalog[d.number(spawn,7)]['model'], d.number(t,2))
            checked += 1
    result = dict(status='PASS',stage=STAGE,enemy=ENEMY,ai=AI,mode=MODE,
                  unchanged_other_stages=len(b)-1,unchanged_other_castle_stages=len(castle_floors)-1,checked_spawn_pairs=checked,
                  donor_ai=graph,collision_clearance='not measured; user test pending',
                  rule='known model/background exclusion only; unknown models are not certified')
    (cfg.reports / 'boss_arena_validation.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print('Arena validation PASS; one replacement; other stages preserved; runtime pending')


if __name__ == '__main__':
    main()
