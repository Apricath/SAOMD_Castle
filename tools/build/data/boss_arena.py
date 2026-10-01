"""R21 arena hotfix: use a complete original shallow-arena solo encounter.

This is a bounded repair, not a universal collision-size classifier. Unknown
models and the protected Pristine 60F identity still need separate review.
"""
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor

STAGE = 485601801
OLD_ENEMY, OLD_AI, OLD_MODE = 1240094, 990000301, 1
ENEMY, AI, MODE, DONOR = 3010055, 301000117, 34, 470401301
BACKGROUND = 802503
# User-confirmed incompatibility: applies to every variant of the same model,
# including protected identities and later replacements in this background.
BLOCKED_MODEL_BACKGROUNDS = {(12400, BACKGROUND)}
PLACEMENT_FIELDS = {0, 1, 2, 3, 4, 13, 14}


def stages(d):
    return {d.number(t, 0): t for g in d.vector(d.root, 1) for t in d.vector(g, 1)}


def assert_arena_pair(model, background):
    assert (model, background) not in BLOCKED_MODEL_BACKGROUNDS, (
        'Known Boss/arena mismatch', model, background)


def patch(raw, original):
    d, source = Data(raw), Data(original)
    t = stages(d)[STAGE]
    assert d.number(t, 2) == BACKGROUND
    spawns = d.vector(t, 9)
    assert len(spawns) == 1
    s = spawns[0]
    assert tuple(d.number(s, f) for f in (7, 5, 6)) == (OLD_ENEMY, OLD_AI, OLD_MODE)
    assert all(not d.number(s, f) for f in (12, 15, 16, 21))
    donor = stages(source)[DONOR]
    assert len(source.vector(donor, 9)) == 1
    assert all(not source.vector(donor, f) for f in (11, 12, 13))
    p = source.vector(donor, 9)[0]
    assert tuple(source.number(p, f) for f in (7, 5, 6)) == (ENEMY, AI, MODE)
    assert all(not source.number(p, f) for f in (12, 15, 16, 21))
    values = source.scalars(p)
    old = d.scalars(s)
    for f in PLACEMENT_FIELDS:
        values.pop(f, None)
        if f in old:
            values[f] = old[f]
    ed = ExactEditor(d)
    groups = []
    for group in d.vector(d.root, 1):
        rows = [ed.clone(row, (9,), refs={9: ed.vector([ed.table(values)])})
                if d.number(row, 0) == STAGE else ed.old(row)
                for row in d.vector(group, 1)]
        groups.append(ed.clone(group, (1,), refs={1: ed.vector(rows)}))
    return ed.finish(ed.clone(d.root, (1, 2), refs={1: ed.vector(groups)}))


def main():
    path = cfg.resources / 'patched_assets/stage.bin'
    before = path.read_bytes()
    with ZipFile(cfg.apk) as z:
        after = patch(before, z.read('assets/en/data/stage.bin'))
    # Retain the exact input graph for scope validation of every other stage.
    (cfg.resources / 'boss_arena_input_stage.bin').write_bytes(before)
    path.write_bytes(after)
    catalog = {e['id']: e for e in json.loads((cfg.analysis / 'enemy_catalog.json').read_text())}
    stats = {e['id']: e for e in json.loads((cfg.analysis / 'enemy_stats.json').read_text())}
    audit_path = cfg.resources / 'encounter_audit.json'
    audit = json.loads(audit_path.read_text())
    row = next(r for r in audit if r['quest'] == 4856018 and r['floor'] == 40)
    old = dict(row['enemies'][0])
    e, st = catalog[ENEMY], stats[ENEMY]['stats']
    row['enemies'][0].update(id=ENEMY, source_id=ENEMY, name=e['name'], model=e['model'],
                            element=e['fields']['5'], template_stage=DONOR,
                            hp_bars=st[0][0] >> 16, weapon_multipliers=st[0][10:14],
                            arena_replaces=OLD_ENEMY)
    audit_path.write_text(json.dumps(audit, indent=2), encoding='utf8')
    report = dict(version='R21 emulator arena1', stage=STAGE, background=BACKGROUND,
                  before=old, after=row['enemies'][0], old_ai=OLD_AI, old_mode=OLD_MODE,
                  ai=AI, mode=MODE, donor_stage=DONOR,
                  hp_before=stats[OLD_ENEMY]['stats'][0][2], hp_after=st[0][2],
                  donor_arena=[4500, 480], target_arena=[4500, 500],
                  scope='one stage; no model scaling, enemy data, maps or wave changes',
                  runtime='PENDING USER TEST; original Boss acceptance does not transfer')
    (cfg.resources / 'boss_arena_audit.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
