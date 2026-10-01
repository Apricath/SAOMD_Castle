"""Validate the generated AI graph and exact scope against pristine resources."""
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.boss_ai import TARGETS, EXTRA_PROFILES, build_ai, selections


def validate(original, patched, stage_raw, enemy_aliases=None, arena_replacement=False):
    enemy_aliases = enemy_aliases or {}
    old, new, stage = Data(original), Data(patched), Data(stage_raw)
    # Byte-preserved original graph, including opaque action/animation pointers.
    shift = len(patched) - len(original)
    assert patched[shift:] == original
    new_headers = {new.number(t, 0): t for t in new.vector(new.root, 0)}
    new_groups = {new.number(t, 0): t for t in new.vector(new.root, 1)}
    for field, index in ((0, new_headers), (1, new_groups)):
        old_rows = old.vector(old.root, field)
        from tools.build.data.sparkly_music import TRIO
        assert len(index) == len(old_rows) + len(TARGETS) + len(TRIO) + len(EXTRA_PROFILES)
        for row in old_rows:
            assert index[old.number(row, 0)] == shift + row
    headers = {old.number(t, 0): t for t in old.vector(old.root, 0)}
    groups = {old.number(t, 0): t for t in old.vector(old.root, 1)}
    for _, donor, _, private in [*TARGETS.values(), *EXTRA_PROFILES]:
        header = new_headers[private * 100 + 1]
        assert new.number(header, 1) == private
        group = new_groups[private]
        source = groups[old.number(headers[donor], 1)]
        for field in (1, 5):
            assert new.target(group, field) == shift + old.target(source, field)
        for field, rows in zip((2, 3, 4), selections(old, source)):
            assert new.vector(group, field) == [shift + p for p in rows]
        choices = new.vector(group, 3)
        weighted = {new.number(r, 10) for r in choices if new.number(r, 7)}
        assert len(weighted) >= 2  # no single special-move loop
        assert all(new.number(r, 1) == 1 for r in choices)
        assert all(new.number(r, 14) == 1 for r in new.vector(group, 4))
    found = {}
    private_ids = {p * 100 + 1 for _, _, _, p in TARGETS.values()}
    for g in stage.vector(stage.root, 1):
        for t in stage.vector(g, 1):
            sid = stage.number(t, 0)
            for s in stage.vector(t, 9):
                aid = stage.number(s, 5)
                if aid in private_ids:
                    assert sid in TARGETS
                    enemy, _, _, private = TARGETS[sid]
                    assert aid == private * 100 + 1
                    assert stage.number(s, 6) == 1 and enemy_aliases.get(stage.number(s, 7), stage.number(s, 7)) == enemy
                    found[sid] = found.get(sid, 0) + 1
    expected = dict.fromkeys(TARGETS, 1)
    if arena_replacement:
        from tools.build.data.boss_arena import STAGE, ENEMY, AI, MODE
        expected.pop(STAGE)
        t = next(t for g in stage.vector(stage.root, 1) for t in stage.vector(g, 1) if stage.number(t, 0) == STAGE)
        assert len(stage.vector(t, 9)) == 1
        s = stage.vector(t, 9)[0]
        assert tuple(stage.number(s, f) for f in (7, 5, 6)) == (ENEMY, AI, MODE)
    assert found == expected


def main():
    with ZipFile(cfg.apk) as z:
        raw = z.read('assets/en/data/ai.bin')
    out = cfg.resources / 'patched_assets'
    patched = (out / 'ai.bin').read_bytes()
    aliases={v['id']:v['hp_clone_of'] for v in json.loads((cfg.resources/'enemy_variants.json').read_text()) if 'hp_clone_of' in v}
    validate(raw, patched, (out / 'stage.bin').read_bytes(), aliases, arena_replacement=True)
    assert patched == build_ai(raw)[0]
    report = dict(status='PASS', profiles=len(TARGETS), affected_stages=sorted(TARGETS),
        original_ai='byte-preserved', actions='original definitions and selection weights',
        terminal_modes='not reachable in private profiles', runtime='NOT RUN; phone acceptance pending')
    (cfg.reports / 'boss_ai_validation.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
