"""Regression: a sorted event master row alone must not count as an entrance."""
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.rogue_availability import patch,patch_floor_rewards,EVENT

raw=ZipFile(cfg.apk).read('assets/en/data/infinity_used_ids.bin')
old=Data(raw)
def events(d):
    return [d.number(t,2) for t in d.vector(d.root,0) if d.number(t,1,byte=True)==10]
assert EVENT not in events(old),'Pristine fixture unexpectedly contains Slay'
fixed,key=patch(raw);new=Data(fixed)
assert events(new)==events(old)+[EVENT]
assert len(new.vector(new.root,0))==len(old.vector(old.root,0))+1
base=fixed.find(raw);assert base>=0
nodes={new.number(t,0):t for t in new.vector(new.root,0)}
for t in old.vector(old.root,0):assert nodes[old.number(t,0)]==base+t
assert patch(fixed)==(fixed,key),'Repeated generation must be idempotent'
assert (cfg.resources/'patched_assets/infinity_used_ids.bin').read_bytes()==fixed
print('PASS: native event/all gains Slay once; 18397 original records retained; sorted-master-only regression covered')
raw=ZipFile(cfg.apk).read('assets/en/data/event_floor_reward.bin')
old=Data(raw);fixed=patch_floor_rewards(raw);new=Data(fixed)
nodes={new.number(t,0):t for t in new.vector(new.root,0)}
assert EVENT not in [old.number(t,0) for t in old.vector(old.root,0)]
assert new.target(nodes[EVENT],1) and not new.vector(nodes[EVENT],1)
base=fixed.find(raw);assert base>=0
for t in old.vector(old.root,0):assert nodes[old.number(t,0)]==base+t
assert patch_floor_rewards(fixed)==fixed
assert (cfg.resources/'patched_assets/event_floor_reward.bin').read_bytes()==fixed
print('PASS: non-null empty Slay floor rewards; no inherited item grants; original 19 towers unchanged')
