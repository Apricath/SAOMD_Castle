"""Register Slay with the offline driver's native event/all allow-list."""
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.base_stages import ExactEditor
from tools.build.data.rogue import EVENT

def patch(raw):
    d=Data(raw);rows=d.vector(d.root,0)
    matches=[t for t in rows if d.number(t,1,byte=True)==10 and d.number(t,2)==EVENT]
    if matches:
        assert len(matches)==1,'Duplicate Slay availability record'
        return raw,d.number(matches[0],0)
    key=max(d.number(t,0) for t in rows)+1
    ed=ExactEditor(d)
    new=ed.table({0:(key,4),1:(10,1),2:(EVENT,4)})
    root=ed.clone(d.root,(0,),refs={0:ed.vector([*[ed.old(t) for t in rows],new])})
    return ed.finish(root),key

def patch_floor_rewards(raw):
    # Castle's entrance dereferences this vector before checking its length.
    # Slay grants its own characters; an empty vector is valid, a missing group
    # is not. Never inherit another Castle's item/currency rewards.
    d=Data(raw);rows=d.vector(d.root,0)
    existing=[t for t in rows if d.number(t,0)==EVENT]
    if existing:
        assert len(existing)==1 and d.target(existing[0],1) and not d.vector(existing[0],1)
        return raw
    ed=ExactEditor(d);nodes={d.number(t,0):ed.old(t) for t in rows}
    nodes[EVENT]=ed.table({0:(EVENT,4)},{1:ed.vector([])})
    return ed.finish(ed.clone(d.root,(0,),refs={0:ed.vector([nodes[k] for k in sorted(nodes)])}))

def main():
    name='infinity_used_ids.bin';out=cfg.resources/'patched_assets'/name
    raw=out.read_bytes() if out.exists() else ZipFile(cfg.apk).read('assets/en/data/'+name)
    baseline=cfg.resources/'rogue_input'/name
    if not baseline.exists():baseline.write_bytes(raw)
    fixed,key=patch(raw);out.write_bytes(fixed)
    floor_name='event_floor_reward.bin';floor_out=cfg.resources/'patched_assets'/floor_name
    floor_raw=floor_out.read_bytes() if floor_out.exists() else ZipFile(cfg.apk).read('assets/en/data/'+floor_name)
    floor_base=cfg.resources/'rogue_input'/floor_name
    if not floor_base.exists():floor_base.write_bytes(floor_raw)
    floor_out.write_bytes(patch_floor_rewards(floor_raw))
    report={'event':EVENT,'record':key,'category':10,'asset':name,
            'consumer_arm32':'DummyDriver event/all 0xa9fc50 -> 0xa9d418 -> MasterData+0x500',
            'consumer_arm64':'MasterData+0xa00 -> 0x12bd360',
            'floor_reward':'Non-null empty vector for Slay; native item rewards disabled',
            'scope':'Add one event ID and its empty floor reward group; preserve all original records'}
    (cfg.reports/'rogue-availability.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('Slay event/all registration:',key,EVENT)

if __name__=='__main__':main()
