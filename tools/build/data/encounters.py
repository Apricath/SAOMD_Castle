"""Reconstruct encounters from surviving enemies and matching native AI models.

The lost server waves cannot be recovered. This keeps the original maps and
checkpoint layout, selects existing enemy variants, and reports actual advice.
"""
from tools.build.config import cfg, ROOT as PROJECT
import collections
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

HERE = cfg.resources
ROOT = PROJECT
from tools.build.data.base_stages import ExactEditor
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import encrypt, text
from tools.build.data.sparkly_music import TRIO, WAVE_STAGES, CHAIN_DONOR

ELEMENT = {1: 'Non', 2: 'Fire', 3: 'Water', 4: 'Wind', 5: 'Holy', 6: 'Dark', 7: 'Earth'}
# Enemy element -> recommended attacker. Non has no elemental weakness.
COUNTER = {2: 'Water', 3: 'Earth', 4: 'Fire', 5: 'Dark', 6: 'Holy', 7: 'Wind'}
WEAPON = {'Slash': 10, 'Thrust': 11, 'Strike': 12, 'Magic': 13}
NORMAL = {10100, 10200, 10300, 10500, 10600, 10700, 10800,
          11100, 11200, 11700, 11800, 12100, 12600, 14400}
SPECIES = {'Wolf': 10200, 'Lizard': 11700, 'Mantis': 10500, 'Slime': 14400,
           'Gerbera': 11200, 'Toad': 12100, 'Boar': 10100, 'Golem': 10600}

def is_normal(enemy, rows):
    # A shared model ID can also have boss-sized or humanoid-boss variants.
    # Require the small-enemy flag as well as a known ordinary species.
    return (enemy['model'] in NORMAL and enemy['fields'].get('30', 0) == 1
            and all(row[0] >> 16 == 1 for row in rows)
            and not enemy['name'].startswith(('Giant ', 'Large '))
            and enemy['name'] != 'Glutton the Frost Giant')
# The paired bosses are deliberately kept together on Floor 100. Names below
# were cross-checked against original sprite atlases and the event banners.
BANNER = {
    485101: [('The Gleam Eyes', 1)],
    485201: [('Lord Black Knight', None)],
    485301: [('The Armored Gleam Eyes', 3), ('The Golden Gleam Eyes', 1)],
    485401: [('The Skull Reaper', 1)],
    485601: [(r[1], r[2]) for r in TRIO],
    485701: [('Cyber Combat Demon', 1), ('Cyber Mud Demon', 7)],
}


def reconstruct():
    catalog = {r['id']: r for r in json.loads((cfg.analysis / 'enemy_catalog.json').read_text(encoding='utf8'))}
    stats = {r['id']: r for r in json.loads((cfg.analysis / 'enemy_stats.json').read_text(encoding='utf8'))}
    candidates = json.loads((cfg.analysis / 'encounter_candidates.json').read_text(encoding='utf8'))
    by_model = collections.defaultdict(list)
    for r in candidates:
        by_model[r['model']].append(r)
    contract = json.loads((cfg.analysis / 'castle_original_contract.json').read_text(encoding='utf8'))
    quests = {s['quest_key']: (e['event'], s) for e in contract for s in e['segments']}
    original = zipfile.ZipFile(cfg.apk)
    source = Data(original.read('assets/en/data/stage.bin'))
    stage = Data((HERE / 'patched_assets/stage.bin').read_bytes())
    bg = Data(original.read('assets/en/data/background.bin'))
    backgrounds = {bg.number(t, 0): t for t in bg.vector(bg.root, 0)}
    edit = ExactEditor(stage)
    # Donor spawn nodes live in the embedded, pristine graph in this editor.
    # Translate their original file offsets to the retained source graph.
    pristine = stage.raw.find(source.raw)
    assert pristine >= 0
    chain_stage = next(t for g in source.vector(source.root, 1)
                       for t in source.vector(g, 1) if source.number(t, 0) == CHAIN_DONOR)
    chain_spawns = sorted(source.vector(chain_stage, 9), key=lambda s: source.number(s, 0))
    assert [(source.number(s, 15), source.number(s, 16)) for s in chain_spawns] == [(0, 1), (1, 2), (2, 0)]
    audit = []
    variants = {}
    variant_defs = []
    quest_enemies = collections.defaultdict(list)

    def attr(e):
        return e['fields'].get('5', 1)

    def select(pool, element, weapon, level, seed, species=None):
        usable = [e for e in pool if e['model'] in by_model and e['id'] in stats and stats[e['id']]['stats']]
        if element is not None:
            matching = [e for e in usable if attr(e) == element]
            if matching:
                usable = matching
        if weapon:
            matching = [e for e in usable if stats[e['id']]['stats'][0][WEAPON[weapon]] > 10000]
            if matching:
                usable = matching
        if species:
            matching = [e for e in usable if e['model'] == species]
            if matching:
                usable = matching
        assert usable, (element, weapon, species)
        # Prefer level-appropriate records with no extra passive gimmicks.
        def score(e):
            st = stats[e['id']]
            return (attr(e) != element if element is not None else False,
                    min(abs((row[0] & 65535) - level) for row in st['stats']),
                    bool(st['buffs']))
        best = min(map(score, usable))
        variants = sorted([e for e in usable if score(e) == best], key=lambda e: e['id'])
        return variants[seed % len(variants)]

    def tune(enemy, element, weapons):
        rows = stats[enemy['id']]['stats']
        if attr(enemy) == element and all(all(r[WEAPON[w]] > 10000 for w in weapons) for r in rows):
            return enemy
        key = (enemy['id'], element, tuple(weapons))
        if key in variants:
            return variants[key]
        import copy
        result = copy.deepcopy(enemy)
        # Native shard selection is ((id - 1000) % 99) + 1.
        # Multiples of 99 keep the new row in the donor's original file.
        new_id = enemy['id'] + 990000000 + 99 * len(variant_defs)
        assert new_id not in catalog
        result['id'] = new_id
        result['fields']['0'] = new_id
        result['fields']['5'] = element
        result['source_id'] = enemy['id']
        st = copy.deepcopy(stats[enemy['id']])
        st['id'] = new_id
        for r in st['stats']:
            for w in weapons:
                r[WEAPON[w]] = max(15000, r[WEAPON[w]])
        stats[new_id] = st
        variants[key] = result
        variant_defs.append(result)
        return result

    def enemy_wave(event, segment, floor):
        info = segment['info'].replace('Thurst', 'Thrust')
        level = int(re.search(r'Lv:\s*(\d+)', info)[1])
        advice = '\n'.join(line for line in info.splitlines() if 'Better for' in line)
        elements = [k for k, v in COUNTER.items() if re.search(r'\b' + v + r'\b', advice)]
        if not elements:
            elements = [k for k, v in ELEMENT.items() if re.search(r'\b' + v + r'(?:-Attr\.|-elem\.)', info)]
        if not elements:
            elements = [1, 2, 3, 4, 5, 6] if 'Multi' in info else [1]
        weapons = [w for w in WEAPON if w in advice]
        # Explicit boss-element descriptions take priority over inferred advice.
        explicit = [k for k, v in ELEMENT.items() if re.search(r'\b' + v + r'(?:-Attr\.|-elem\.)', info)]
        if 'Non, Earth-elem.' in info:
            explicit = [1, 7]
        if explicit:
            elements = explicit
        if event == 485601 and floor in (60, 80, 100):
            chosen = TRIO[:1] if floor == 60 else TRIO
            assert set(r[2] for r in chosen) == set(elements)
            return [catalog[r[0]] for r in chosen], level, True
        special = BANNER.get(event) if floor in (60, 100) else None
        if special:
            assert 'DANGER' in info and floor == segment['stages'][-1]['floor'], (event, floor)
            wanted = special if floor == 100 else special[:1]
            picked = []
            for name, element in wanted:
                pool = [e for e in catalog.values() if e['name'].casefold() == name.casefold()]
                assert pool, name
                desired = elements[len(picked) % len(elements)]
                picked.append(tune(select(pool, desired, None, level, 0), desired, weapons))
            return picked, level, True
        boss = 'DANGER' in info and floor == segment['stages'][-1]['floor']
        pool = [e for e in catalog.values() if (e['fields'].get('30', 0) == 0 and e['model'] >= 10000)
                if e['model'] in by_model] if boss else [e for e in catalog.values() if is_normal(e, stats[e['id']]['stats'])]
        species = next((m for word, m in SPECIES.items() if word in info), None)
        if species and not boss:
            matching = [e for e in pool if e['model'] == species and e['model'] in by_model and e['id'] in stats and stats[e['id']]['stats']]
            if matching:
                pool = matching
        count = max(len(elements), len(weapons), 1 if boss else 3)
        return [tune(select(pool, elements[j % len(elements)], weapons[j % len(weapons)] if weapons else None, level,
                       floor + j, species), elements[j % len(elements)], weapons) for j in range(count)], level, boss

    groups = []
    for group in stage.vector(stage.root, 1):
        q = stage.number(group, 0)
        if q not in quests:
            groups.append(edit.old(group))
            continue
        event, segment = quests[q]
        rows = []
        for row in stage.vector(group, 1):
            floor, background = stage.number(row, 26), stage.number(row, 2)
            selected, level, boss = enemy_wave(event, segment, floor)
            width, depth = [bg.number(backgrounds[background], f) for f in (2, 3)]
            nodes = []
            details = []
            for j, enemy in enumerate(selected):
                choices = by_model[enemy['model']]
                donor = min(choices, key=lambda d: (d['enemy'] != enemy.get('source_id', enemy['id']), d['background'] != background, d['stage']))
                music = next((r for r in TRIO if r[0] == enemy['id']), None) if event == 485601 and floor in (60, 80, 100) else None
                if music:
                    donor = next(d for d in choices if d['stage'] == music[3])
                p = pristine + donor['spawn']
                assert stage.number(p, 7) == donor['enemy']
                f32 = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
                changes = {0: (floor * 100 + j + 1, 4), 7: (enemy['id'], 4), 13: (level, 4),
                           2: (f32(width * (0.64 + 0.09 * (j % 3))), 4),
                           4: (f32(depth * (0.3 + 0.2 * (j % 3))), 4),
                           8: (1, 1), 14: (2 if boss else 1, 1), 17: (1, 1)}
                if music:
                    changes.update({5: (music[6] * 100 + 1, 4), 6: (music[7], 4)})
                if stage.number(row, 0) in WAVE_STAGES:
                    # Native f01e1c / f01e60 map vtable 0x22 / 0x24 to
                    # appear_id / dead_appear_id, i.e. spawn fields 15 / 16.
                    changes.update({15: (j, 4), 16: (j + 1 if j < 2 else 0, 4),
                                    21: (0, 1)})  # every wave counts for clear
                # Ordinary enemy records must not request a boss entrance.
                nodes.append(edit.clone(p, changes=changes, remove=() if boss else (15, 16)))
                details.append({'id': enemy['id'], 'name': enemy['name'], 'model': enemy['model'],
                                'source_id': enemy.get('source_id', enemy['id']), 'element': attr(enemy), 'template_stage': donor['stage'],
                                'hp_bars': min(stats[enemy['id']]['stats'], key=lambda s: abs((s[0]&65535)-level))[0] >> 16,
                                'weapon_multipliers': stats[enemy['id']]['stats'][0][10:14]})
            refs = {9: edit.vector(nodes)}
            if stage.number(row, 0) in WAVE_STAGES:
                # Native death relay is condition type 4. Packed donor values
                # 259 / 515 had low byte 3 and were NOT death conditions.
                refs[11] = edit.vector([edit.table({0:(wave,4),1:(4,1)}) for wave in (1,2)])
            rows.append(edit.clone(row, (9, 11), refs=refs))
            quest_enemies[q].extend(details)
            audit.append({'event': event, 'quest': q, 'floor': floor, 'background': background,
                          'boss': boss, 'level': level, 'enemies': details})
        groups.append(edit.clone(group, (1,), refs={1: edit.vector(rows)}))
    root = edit.clone(stage.root, (1, 2), refs={1: edit.vector(groups)})
    (HERE / 'patched_assets/stage.bin').write_bytes(edit.finish(root))

    # Publish advice derived from the enemies actually installed. Retain the
    # original level and layout, not unsupported claims about lost wave data.
    eq = Data(original.read('assets/en/data/quest.bin'))
    patched_quest = bytearray(eq.raw)
    changed_info = []
    for row in eq.vector(eq.root, 0):
            q = eq.number(row, 3)
            if q not in quest_enemies:
                continue
            enemies = quest_enemies[q]
            original_info = quests[q][1]['info']
            assert text(eq, row, 23) == original_info, q
            actual = original_info.replace('Thurst', 'Thrust')
            # Append the string and retarget just its uoffset. Every other
            # byte and every unknown pointer in the original graph survives.
            encoded = encrypt(actual)
            patched_quest.extend(b'\0' * (-len(patched_quest) % 4))
            target = len(patched_quest)
            patched_quest.extend(struct.pack('<I', len(encoded)) + encoded + b'\0')
            field = eq.fields(row)[23]
            struct.pack_into('<I', patched_quest, field, target - field)
            changed_info.append({'quest': q, 'original': original_info, 'rebuilt': actual})
    (HERE / 'patched_assets/quest.bin').write_bytes(patched_quest)
    # Add Castle-only enemy variants; preserve original rows byte-for-byte.
    for filename in sorted({e['file'] for e in variant_defs}):
        d = Data(original.read(filename)); ed = ExactEditor(d)
        existing = {d.number(t, 0): t for t in d.vector(d.root, 0)}
        nodes = {key: ed.old(p) for key, p in existing.items()}
        for e in [v for v in variant_defs if v['file'] == filename]:
            raw = b''.join(struct.pack('<32I', *r) for r in stats[e['id']]['stats'])
            builder = ed.builder
            builder.StartVector(128, len(raw)//128, 4)
            builder.head -= len(raw)
            builder.Bytes[builder.head:builder.head+len(raw)] = raw
            levels = builder.EndVector()
            nodes[e['id']] = ed.clone(existing[e['source_id']],
                (1,2,4,8,14,16,24,31,34), changes={0:(e['id'],4),5:(e['fields']['5'],1)}, refs={16:levels})
        root = ed.clone(d.root, (0,), refs={0:ed.vector([nodes[k] for k in sorted(nodes)])})
        dest = HERE/'patched_assets'/filename.removeprefix('assets/en/data/')
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(ed.finish(root))
    (HERE/'enemy_variants.json').write_text(json.dumps([dict(e, stats=stats[e['id']]['stats']) for e in variant_defs],indent=2),encoding='utf8')
    (HERE / 'encounter_audit.json').write_text(json.dumps(audit, indent=2), encoding='utf8')
    (HERE / 'info_audit.json').write_text(json.dumps(changed_info, indent=2), encoding='utf8')
    print(json.dumps({'rebuilt_floors': len(audit), 'distinct_enemies': len({e['id'] for a in audit for e in a['enemies']}), 'info_rows': len(changed_info)}))


if __name__ == '__main__':
    reconstruct()
