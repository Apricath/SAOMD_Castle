"""Validate R16 original-ID trio, native wave graph, and bounded AI profiles."""
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.boss_ai import selections
from tools.build.data.sparkly_music import TRIO, MUSIC_STAGES, WAVE_STAGES, CHAIN_DONOR


def main():
    out = cfg.resources / 'patched_assets'
    stage = Data((out / 'stage.bin').read_bytes())
    ai = Data((out / 'ai.bin').read_bytes())
    with ZipFile(cfg.apk) as z:
        old_stage = Data(z.read('assets/en/data/stage.bin'))
        old_ai = Data(z.read('assets/en/data/ai.bin'))
    stages = {stage.number(t, 0): t for g in stage.vector(stage.root, 1) for t in stage.vector(g, 1)}
    donor = next(t for g in old_stage.vector(old_stage.root, 1)
                 for t in old_stage.vector(g, 1) if old_stage.number(t, 0) == CHAIN_DONOR)
    shift = stage.raw.find(old_stage.raw)
    assert shift >= 0
    catalog = {r['id']: r for r in json.loads((cfg.analysis / 'enemy_catalog.json').read_text())}
    headers = {ai.number(t, 0): t for t in ai.vector(ai.root, 0)}
    groups = {ai.number(t, 0): t for t in ai.vector(ai.root, 1)}
    old_headers = {old_ai.number(t, 0): t for t in old_ai.vector(old_ai.root, 0)}
    old_groups = {old_ai.number(t, 0): t for t in old_ai.vector(old_ai.root, 1)}
    ai_shift = ai.raw.find(old_ai.raw)
    assert ai_shift >= 0
    for enemy, name, element, _, donor_ai, _, private, mode in TRIO:
        assert catalog[enemy]['name'] == name and catalog[enemy]['fields']['5'] == element
        assert ai.number(headers[private * 100 + 1], 1) == private
        g = groups[private]
        source = old_groups[old_ai.number(old_headers[donor_ai], 1)]
        for f, rows in zip((2, 3, 4), selections(old_ai, source, mode)):
            assert ai.vector(g, f) == [ai_shift + r for r in rows]
        choices = ai.vector(g, 3)
        assert len({ai.number(r, 10) for r in choices if ai.number(r, 7)}) >= 2
    found = []
    for sid, t in stages.items():
        spawns = stage.vector(t, 9)
        music = [s for s in spawns if stage.number(s, 5) in {r[6] * 100 + 1 for r in TRIO}]
        if not music:
            continue
        assert sid in MUSIC_STAGES
        found.append(sid)
        expected = TRIO if sid in WAVE_STAGES else TRIO[:1]
        assert len(spawns) == len(expected)
        for s, r in zip(spawns, expected):
            assert (stage.number(s, 7), stage.number(s, 5), stage.number(s, 6)) == (r[0], r[6] * 100 + 1, r[7])
            assert not stage.number(s, 21, byte=True)
        if sid in WAVE_STAGES:
            assert [(stage.number(s, 15), stage.number(s, 16)) for s in spawns] == [(0, 1), (1, 2), (2, 0)]
            assert [(stage.number(c,0),stage.number(c,1,byte=True)) for c in stage.vector(t,11)] == [(1,4),(2,4)]
            assert len([s for s in spawns if not stage.number(s, 15)]) == 1
            assert not stage.vector(t, 13)  # donor rewards/cutscenes were not imported
    assert set(found) == MUSIC_STAGES
    report = dict(status='PASS', stages=sorted(found), waves=sorted(WAVE_STAGES),
                  original_enemy_ids=[r[0] for r in TRIO], native_fields='15 appear_id; 16 dead_appear_id; 21 ignore_clear_target',
                  runtime='NOT RUN; phone acceptance pending')
    (cfg.reports / 'sparkly_music_validation.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
