"""Isolate reported Castle encounters from donor-event AI phase machines.

Reuse the same model's original ordinary-mode action selection and definitions.
Original AI headers/groups remain byte-identical; explicit Sparkly spawns opt in.
This is an offline reconstruction, not a claim to recover the lost event AI.
"""
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor
from tools.build.data.sparkly_music import TRIO

# stage: (expected enemy, donor AI, donor mode, private group)
TARGETS = {
    485601302: (2100049, 210000106, 29, 9900001),
    485601502: (2050163, 205000119, 78, 9900002),
    485601801: (1240094, 124000114, 111, 9900003),
    485602002: (1270019, 127000105, 17, 9900004),
    485603802: (2100222, 210000106, 29, 9900005),
    485604304: (2050085, 205000119, 78, 9900006),
}
# R21: shared ordinary-mode profiles, explicitly installed by boss_r21.
# (representative enemy, original donor AI, old entry mode, private group)
EXTRA_PROFILES = [(992051471,205000119,78,9900010),
                  (1190100,119000122,72,9900011),
                  (991193349,119000138,157,9900012),
                  (1240001,124000114,111,9900013)]


def selections(d, group, mode=1):
    modes = [r for r in d.vector(group, 2) if d.number(r, 0) == mode]
    choices = [r for r in d.vector(group, 3)
               if not d.number(r, 0) and d.number(r, 1) == mode]
    # Retain same-mode local reactions (e.g. hit/parry responses), never
    # donor-specific events or transitions to a cinematic/terminal mode.
    reactions = [r for r in d.vector(group, 4)
                 if not d.number(r, 53) and d.number(r, 14) == mode
                 and d.number(r, 4, byte=True) == 2
                 and (d.number(r, 1, byte=True) == 1 or
                      (d.number(r, 1, byte=True) == 2 and d.number(r, 2) == mode))]
    assert len(modes) == 1 and choices
    assert not d.number(modes[0], 6, byte=True)
    assert not d.number(modes[0], 7, byte=True)
    actions = {d.number(r, 0) for r in d.vector(group, 1)}
    assert all(d.number(r, 10) in actions for r in choices)
    assert all(d.number(r, 15) in actions for r in reactions)
    return modes, choices, reactions


def build_ai(raw):
    d = Data(raw)
    ed = ExactEditor(d)
    headers = {d.number(t, 0): t for t in d.vector(d.root, 0)}
    groups = {d.number(t, 0): t for t in d.vector(d.root, 1)}
    out_headers = {k: ed.old(t) for k, t in headers.items()}
    out_groups = {k: ed.old(t) for k, t in groups.items()}
    audit = []
    profiles = list(TARGETS.items()) + [(0, (r[0], r[4], r[5], r[6])) for r in TRIO] + [(0,r) for r in EXTRA_PROFILES]
    for stage, (enemy, donor, old_mode, private_group) in profiles:
        private_ai = private_group * 100 + 1
        assert private_ai not in headers and private_group not in groups
        header = headers[donor]
        group_id = d.number(header, 1)
        group = groups[group_id]
        selected_mode = next((r[7] for r in TRIO if r[6] == private_group), 1)
        modes, choices, reactions = selections(d, group, selected_mode)
        refs = {i: ed.vector([ed.old(t) for t in rows])
                for i, rows in ((2, modes), (3, choices), (4, reactions))}
        out_groups[private_group] = ed.clone(group, (1, 2, 3, 4, 5),
            changes={0: (private_group, 4)}, refs=refs)
        out_headers[private_ai] = ed.clone(header, (2,),
            changes={0: (private_ai, 4), 1: (private_group, 4)})
        audit.append(dict(stage=stage, enemy=enemy, donor_ai=donor,
            donor_group=group_id, donor_mode=old_mode,
            ai=private_ai, group=private_group, mode=selected_mode,
            actions=sorted({d.number(r, 10) for r in choices}),
            reactions=[d.number(r, 0) for r in reactions]))
    root = ed.clone(d.root, (0, 1), refs={
        0: ed.vector([out_headers[k] for k in sorted(out_headers)]),
        1: ed.vector([out_groups[k] for k in sorted(out_groups)])})
    return ed.finish(root), audit


def patch_stages(raw):
    # Both fields already exist with enough storage. In-place scalar edits
    # guarantee every stage setting and all non-target encounters stay intact.
    d = Data(raw)
    patched = bytearray(raw)
    found = set()
    for g in d.vector(d.root, 1):
        for t in d.vector(g, 1):
            sid = d.number(t, 0)
            if sid not in TARGETS:
                continue
            enemy, donor, mode, private_group = TARGETS[sid]
            spawns = [s for s in d.vector(t, 9) if d.number(s, 1, byte=True) == 1]
            assert len(spawns) == 1, (sid, len(spawns))
            s = spawns[0]
            assert (d.number(s, 7), d.number(s, 5), d.number(s, 6)) == (enemy, donor, mode), sid
            fields = d.fields(s)
            for field, value in ((5, private_group * 100 + 1), (6, 1)):
                assert all(not (fields[field] < p < fields[field] + 4)
                           for p in fields.values()), (sid, field)
                patched[fields[field]:fields[field]+4] = value.to_bytes(4, 'little')
            found.add(sid)
    assert found == set(TARGETS), found
    return bytes(patched)


def main():
    with ZipFile(cfg.apk) as z:
        result, audit = build_ai(z.read('assets/en/data/ai.bin'))
    out = cfg.resources / 'patched_assets'
    stage = out / 'stage.bin'
    staged = patch_stages(stage.read_bytes())
    (out / 'ai.bin').write_bytes(result)
    stage.write_bytes(staged)
    (cfg.resources / 'boss_ai_audit.json').write_text(json.dumps(audit, indent=2), encoding='utf8')
    print('Castle-only AI profiles:', len(audit), '; device testing pending')


if __name__ == '__main__':
    main()
