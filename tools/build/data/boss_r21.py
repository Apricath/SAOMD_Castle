"""R21 bounded repairs after admission/HP processing; original inputs untouched."""
import json
import struct
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor

# stage, spawn index -> expected enemy / expected AI / mode / new private AI
TARGETS = {
 (480404704,0):(992051471,205000119,78,990001001),
 (485404704,0):(992051471,205000119,78,990001001),
 (485102402,0):(1190100,119000122,72,990001101),
 (485104002,0):(1190100,119000122,72,990001101),
 (485302801,0):(991193349,119000138,157,990001201),
 (485304701,0):(991193449,119000138,157,990001201),
 (485304701,1):(991193572,119000122,72,990001101),
 (485402901,0):(1240001,124000114,111,990001301),
}
IMMEDIATE = {485601801,485402901}
# Special survival enemy and 54-HP/high-defense challenge enemy are replaced
# by Castle-only ordinary Gleam records. Preserve the Castle element/weakness.
REPLACEMENTS = {1190100:900000213,991193572:900000114}

def patch_stages(raw):
 d=Data(raw);ed=ExactEditor(d);groups=[];audit=[];found=set();immediate=set()
 for g in d.vector(d.root,1):
  rows=[]
  for t in d.vector(g,1):
   sid=d.number(t,0);spawns=d.vector(t,9);nodes=[];changed=False
   for index,s in enumerate(spawns):
    key=(sid,index);changes={};remove=()
    if key in TARGETS:
     enemy,aid,mode,new_ai=TARGETS[key]
     assert (d.number(s,7),d.number(s,5),d.number(s,6))==(enemy,aid,mode),key
     changes={5:(new_ai,4),6:(1,4),7:(REPLACEMENTS.get(enemy,enemy),4)}
     remove=(12,15,16,21);found.add(key)
    if sid in IMMEDIATE:
     assert len(spawns)==1 and d.number(s,15)==1 and not d.vector(t,11),sid
     remove=(12,15,16,21);immediate.add(sid)
    if changes or remove:
     before={f:d.number(s,f) for f in (5,6,7,12,15,16,21)}
     after=dict(before);after.update({f:v[0] for f,v in changes.items()});after.update({f:0 for f in remove})
     audit.append(dict(stage=sid,index=index,before=before,after=after))
     nodes.append(ed.clone(s,changes=changes,remove=remove));changed=True
    else:nodes.append(ed.old(s))
   rows.append(ed.clone(t,(9,),refs={9:ed.vector(nodes)}) if changed else ed.old(t))
  groups.append(ed.clone(g,(1,),refs={1:ed.vector(rows)}))
 assert found==set(TARGETS) and immediate==IMMEDIATE
 return ed.finish(ed.clone(d.root,(1,2),refs={1:ed.vector(groups)})),audit

def main():
 out=cfg.resources/'patched_assets'
 variants_path=cfg.resources/'enemy_variants.json';variants=json.loads(variants_path.read_text())
 catalog={r['id']:r for r in json.loads((cfg.analysis/'enemy_catalog.json').read_text())}
 stats={r['id']:r for r in json.loads((cfg.analysis/'enemy_stats.json').read_text())}
 source=catalog[1190202];assert not source['fields'].get('30') and not stats[1190202]['buffs']
 filename=source['file'].removeprefix('assets/en/data/')
 path=out/filename
 with ZipFile(cfg.apk) as z:raw=path.read_bytes() if path.exists() else z.read(source['file'])
 d=Data(raw);ed=ExactEditor(d);rows={d.number(t,0):ed.old(t) for t in d.vector(d.root,0)}
 donor=next(t for t in d.vector(d.root,0) if d.number(t,0)==1190202)
 for old_id,new_id in REPLACEMENTS.items():
  old=catalog.get(old_id) or next(v for v in variants if v['id']==old_id)
  old_stats=stats[old_id]['stats'] if old_id in stats else old['stats']
  levels=[list(r) for r in stats[1190202]['stats']]
  for r in levels:
   r[10:14]=old_stats[0][10:14]
   if old_id==1190100:r[2]=10000000
  payload=b''.join(struct.pack('<32I',*r) for r in levels)
  b=ed.builder;b.StartVector(128,len(levels),4);b.head-=len(payload);b.Bytes[b.head:b.head+len(payload)]=payload;vector=b.EndVector()
  assert new_id not in rows and new_id not in catalog and all(v['id']!=new_id for v in variants)
  assert (new_id-1000)%99==(1190202-1000)%99  # native resource shard routing
  rows[new_id]=ed.clone(donor,(1,2,4,8,14,16,24,31,34),changes={0:(new_id,4),5:(old['fields']['5'],1)},refs={16:vector})
  variants.append(dict(source,id=new_id,source_id=1190202,fields=dict(source['fields'],**{'0':new_id,'5':old['fields']['5']}),stats=levels,r21_replaces=old_id))
 root=ed.clone(d.root,(0,),refs={0:ed.vector([rows[k] for k in sorted(rows)])});path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(ed.finish(root))
 patched,audit=patch_stages((out/'stage.bin').read_bytes());(out/'stage.bin').write_bytes(patched)
 variants_path.write_text(json.dumps(variants,indent=2),encoding='utf8')
 encounter=cfg.resources/'encounter_audit.json';entries=json.loads(encounter.read_text())
 for row in entries:
  for enemy in row['enemies']:
   if enemy['id'] in REPLACEMENTS:
    old=enemy['id'];v=next(v for v in variants if v['id']==REPLACEMENTS[old])
    enemy.update(id=v['id'],source_id=1190202,name=v['name'],hp_bars=v['stats'][0][0]>>16,r21_replaces=old)
 encounter.write_text(json.dumps(entries,indent=2),encoding='utf8')
 (cfg.resources/'boss_r21_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
 print('R21 repaired spawn records:',len(audit),'; runtime NOT RUN')

if __name__=='__main__':main()
