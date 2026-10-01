"""Independent byte-boundary and routing checks for the entrance-only change."""
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.castle_entries import patch, ORDER, HUNDRED, UNFINISHED, TYPES

with ZipFile(cfg.apk) as z:
    original = z.read('assets/en/data/event.bin')
d = Data(original)
base = bytearray(original)
allowed = set()
for t in d.vector(d.root, 0):
    eid = d.number(t, 0)
    fields = d.fields(t)
    if eid in (485101, 485301):
        base[fields[1]] = 7
    if eid in ORDER:
        allowed.add(fields[18])
        allowed.update(range(fields[6], fields[6] + 4))
base = bytes(base)
actual = (cfg.resources / 'patched_assets/event.bin').read_bytes()
if (cfg.resources/'rogue_input/event.bin').exists():
    # R24 separately proves every old event pointer still targets these bytes.
    from tools.build.validate_rogue import main as validate_slay
    validate_slay()
    actual=(cfg.resources/'rogue_input/event.bin').read_bytes()
assert len(base) == len(actual)
assert {i for i, (a, b) in enumerate(zip(base, actual)) if a != b} <= allowed, 'Unrelated event data changed'
assert actual == patch(base)[0], 'Packaged resource differs from reproducible entry patch'
assert patch(actual)[0] == actual, 'Patch must be idempotent'
new = Data(actual)
rows = {new.number(t, 0): t for t in new.vector(new.root, 0)}
regular = sorted((t for t in rows.values() if new.number(t, 18, byte=True) == 3), key=lambda t: -new.number(t, 6))
assert [new.number(t, 0) for t in regular[:19]] == list(ORDER)
assert len(set(ORDER)) == 19 and len(HUNDRED) == 12 and len(UNFINISHED) == 7
for eid in ORDER:
    assert new.number(rows[eid], 1, byte=True) == TYPES[eid]
# Entry organization must not enroll unfinished gameplay into the Castle save.
import json
contract = json.loads((cfg.resources / 'normalized_contract.json').read_text(encoding='utf8'))
assert {e['event'] for e in contract} == set(HUNDRED)
print('PASS: 19 Regular entrances in fixed order; unrelated bytes, types, IDs and 12-tower contract preserved')
