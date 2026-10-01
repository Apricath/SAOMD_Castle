"""R2: retain Castle presentation and build self-contained 20-floor runs.

Original APK is read-only. R1 is retained for comparison. This does not recreate
the absent server's persistent dungeon party/HP or reset endpoints.
"""
from tools.build.config import cfg, ROOT as PROJECT
import collections
import json
import struct
import sys
import zipfile
from pathlib import Path

ROOT = cfg.resources
from tools.build.data.flatbuffer_tools import Data, Editor
from tools.build.data.domain import CASTLES, SOURCE, f32


class ExactEditor(Editor):
    # Retain every scalar's occupied bytes, including 16-bit values. A wider
    # padding byte is harmless; truncating a genuine uint16 is not.
    def clone(self, at, pointer_fields=(), changes=None, refs=None, remove=()):
        fields = self.data.fields(at)
        vt = at - struct.unpack_from('<i', self.data.raw, at)[0]
        end = at + struct.unpack_from('<H', self.data.raw, vt+2)[0]
        positions = sorted(fields.values()) + [end]
        values = {}
        for k, p in fields.items():
            if k not in pointer_fields:
                gap = positions[positions.index(p)+1]-p
                width = 4 if gap >= 4 else 2 if gap >= 2 else 1
                values[k] = (int.from_bytes(self.data.raw[p:p+width], 'little'), width)
        old_refs = {k: self.old(p) for k in pointer_fields
                    if (p := self.data.target(at, k)) is not None}
        values.update(changes or {})
        old_refs.update(refs or {})
        for k in remove:
            values.pop(k, None)
            old_refs.pop(k, None)
        return self.table(values, old_refs)

    def table(self, values, refs=None, field_count=None):
        refs = refs or {}
        b = self.builder
        b.StartObject(field_count or max([*values, *refs], default=-1)+1)
        for k, (value, width) in values.items():
            {1: b.PrependUint8Slot, 2: b.PrependUint16Slot, 4: b.PrependUint32Slot}[width](k, value, 0)
        for k, value in refs.items():
            b.PrependUOffsetTRelativeSlot(k, value, 0)
        return b.EndObject()


def build(output_root=None, merge_runs=True):
    build_root = Path(output_root) if output_root else ROOT
    out = build_root/'patched_assets'
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(SOURCE) as archive:
        def load(name): return Data(archive.read('assets/en/data/'+name+'.bin'))
        stage, eq, event, bg, level = map(load, ['stage','event_quest_2','event','background','quest_level'])
        groups = {stage.number(g,0):g for g in stage.vector(stage.root,1)}
        stages = {stage.number(t,0):t for g in groups.values() for t in stage.vector(g,1)}
        bgs = {bg.number(t,0):t for t in bg.vector(bg.root,0)}
        levels = {level.number(g,0):next((level.number(t,6) for t in level.vector(g,1)
                   if level.number(t,1,byte=True)==1),0) for g in level.vector(level.root,0)}
        castle_groups = {eq.number(g,0):eq.vector(g,1) for g in eq.vector(eq.root,0) if eq.number(g,0) in CASTLES}
        targets = {eq.number(t,0) for rows in castle_groups.values() for t in rows}
        plans = {q:list(stage.vector(groups[q],1)) for q in targets}
        runs = []
        for eid, rows in castle_groups.items():
            sections = collections.defaultdict(list)
            for row in rows: sections[eq.number(row,5)].append(eq.number(row,0))
            for section, quests in sorted(sections.items()):
                if section==0:
                    continue
                ordered = sorted([t for q in quests for t in plans[q]], key=lambda t:stage.number(t,26))
                endpoint = next(eq.number(row,0) for row in rows
                                if eq.number(row,5)==section and not eq.number(row,2))
                floors = [stage.number(t,26) for t in ordered]
                assert floors==list(range(floors[0],floors[0]+len(floors))), (eid,section,quests,floors)
                assert len(ordered)<100, (eid,section)
                if merge_runs:
                    plans[endpoint] = ordered
                runs.append({'event':eid, 'section':section, 'entry_quest':endpoint,'floors':floors})
        # Only self-contained, first-scene encounters with immediate spawns.
        # R1's Floor 3 used a third-scene donor with conditional reinforcements.
        donors = []
        enemy_ids=set()
        for name in archive.namelist():
            if name.startswith('assets/en/data/enemies/') and name.endswith('.bin'):
                data=Data(archive.read(name))
                enemy_ids.update(data.number(t,0) for t in data.vector(data.root,0))
        for sid, t in stages.items():
            q = stage.number(t,1)
            if q < 4000000 or q in targets or sid != q*100+1:
                continue
            if any(k in stage.fields(t) for k in (12,13,24,25)):
                continue
            mobs = [p for p in stage.vector(t,9) if stage.number(p,1,byte=True)==1]
            if not mobs or any(stage.number(p,8,byte=True)!=1 for p in mobs):
                continue
            if any(stage.number(p,7) not in enemy_ids for p in mobs):
                continue
            donors.append((t,mobs))
        assert donors
        edit = ExactEditor(stage)
        replacements, audit, added_index = {}, [], {}
        for q, source_stages in sorted(plans.items()):
            built = []
            for i, src in enumerate(source_stages):
                floor = stage.number(src,26)
                background = stage.number(src,2)
                source_q = stage.number(src,1)
                sid = q*100+i+1
                boss = floor % 5 == 0
                def score(pair):
                    t, mobs = pair
                    b = stage.number(t,2)
                    return (b!=background, b//100!=background//100,
                            abs(len(mobs)-(1 if boss else 3)),stage.number(t,0))
                # The exact first-two-floor encounter was verified by the user.
                if background==200103 and not boss:
                    donor = stages[416800101]
                    mobs = [p for p in stage.vector(donor,9) if stage.number(p,1,byte=True)==1]
                else:
                    donor, mobs = min(donors,key=score)
                donor_bg = stage.number(donor,2)
                width,depth = (bg.number(bgs[background],f) for f in (2,3))
                sw,sd = (bg.number(bgs[donor_bg],f) for f in (2,3))
                nodes=[]
                for j,p in enumerate(mobs):
                    changes={0:((i+1)*100+j+1,4),13:(levels[source_q],4)}
                    if donor_bg!=background:
                        for field,scale in [(2,width/sw),(4,depth/sd)]:
                            pos=struct.unpack('<f',struct.pack('<I',stage.number(p,field)))[0]
                            changes[field]=(f32(pos*scale),4)
                    nodes.append(edit.clone(p,changes=changes))
                refs={9:edit.vector(nodes)}
                last = i==len(source_stages)-1
                if not last and merge_runs:
                    gate={0:(10001+i,4),1:(f32(width*0.8),4),3:(f32(depth*0.5),4),
                          4:(1,1),5:(sid+1,4),6:(2,1),7:(1,1)}
                    refs[10]=edit.vector([edit.table(gate)])
                # Crucially clone CASTLE settings, not the donor's boss/camera
                # settings. Preserve original floor number and presentation.
                remove=[9,10,11,12,13,24,25]
                remove=[k for k in remove if k not in refs]
                built.append(edit.clone(src,(9,10,11,12,13),
                    changes={0:(sid,4),1:(q,4),5:(int(last),1)},refs=refs,remove=remove))
                added_index[sid]=q
                audit.append({'quest':q,'stage':sid,'source_stage':stage.number(src,0),
                    'floor':floor,'donor':stage.number(donor,0),'enemies':[stage.number(p,7) for p in mobs],
                    'next':0 if last else sid+1,'final':last})
            replacements[q]=edit.clone(groups[q],(1,),refs={1:edit.vector(built)})
        gv=edit.vector([replacements.get(q,edit.old(g)) for q,g in groups.items()])
        indexes={stage.number(t,0):edit.old(t) for t in stage.vector(stage.root,2)
                 if stage.number(t,1) not in targets}
        indexes.update({sid:edit.table({0:(sid,4),1:(q,4)}) for sid,q in added_index.items()})
        iv=edit.vector([indexes[sid] for sid in sorted(indexes)])
        root=edit.clone(stage.root,(1,2),refs={1:gv,2:iv})
        (out/'stage.bin').write_bytes(edit.finish(root))
        # Original event menu layout and group routes, including endpoint buttons.
        # Two of the twelve were already ordinary events in the fan package;
        # leave those as originally supplied instead of inventing missing UI data.
        (out/'event.bin').write_bytes(event.raw)
        (out/'event_quest_2.bin').write_bytes(eq.raw)
        report={'revision':'R2' if merge_runs else 'R4-work-in-progress','merged_runs':merge_runs,'runs':runs,'stage_count':len(audit),'audit':audit,
                'crash_root_cause':'unconfirmed without native crash log',
                'runtime':'not tested; user phone testing requested'}
        (build_root/'rebuild_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({'runs':len(runs),'rebuilt_stage_records':len(audit),'output':str(out)}))

if __name__=='__main__': build()
