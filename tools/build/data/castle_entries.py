"""Group floor-event entrances in Regular without changing gameplay identity."""
import hashlib
import json
import struct
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import text

# Display order only. The seven unfinished events keep their native types and
# are deliberately NOT added to the 12-tower Castle progression contract.
HUNDRED = (485101, 485201, 485301, 485401, 485601, 485701,
           480101, 480201, 480301, 480401, 480501, 480601)
UNFINISHED = (465101, 404901, 406601, 408201, 418501, 450101, 450201)
ORDER = HUNDRED + UNFINISHED
TYPES = {**dict.fromkeys(HUNDRED, 7), 465101: 17,
         **dict.fromkeys((404901, 406601, 408201, 418501), 11),
         **dict.fromkeys((450101, 450201), 13)}
PRIORITY = {eid: 20019 - i for i, eid in enumerate(ORDER)}


def patch(raw):
    d = Data(raw)
    rows = {d.number(t, 0): t for t in d.vector(d.root, 0)}
    assert set(ORDER) <= rows.keys(), 'Missing expected floor event'
    assert max(d.number(t, 6) for eid, t in rows.items() if eid not in ORDER) < min(PRIORITY.values())
    result = bytearray(raw)
    changes = []
    for eid in ORDER:
        t = rows[eid]
        assert d.number(t, 1, byte=True) == TYPES[eid], 'Run after Castle route restoration'
        fields = d.fields(t)
        assert 6 in fields and 18 in fields
        result[fields[18]] = 3
        struct.pack_into('<I', result, fields[6], PRIORITY[eid])
        changes.append(dict(event=eid, name=text(d, t, 2), gameplay_type=TYPES[eid],
                            floor_count=100 if eid in HUNDRED else 50 if eid == 465101 else 25,
                            before_category=d.number(t, 18, byte=True), after_category=3,
                            before_priority=d.number(t, 6), after_priority=PRIORITY[eid],
                            gameplay_status='existing Castle' if eid in HUNDRED else 'unfinished; entrance only'))
    return bytes(result), changes


def main():
    # Merge into the output of routes.restore; reading pristine event.bin here
    # would undo NEW Shadowy/Mirage's restored type=7.
    path = cfg.resources / 'patched_assets/event.bin'
    before = path.read_bytes()
    after, changes = patch(before)
    path.write_bytes(after)
    report = dict(version='R22 fix5', before_sha256=hashlib.sha256(before).hexdigest(),
                  after_sha256=hashlib.sha256(after).hexdigest(), changes=changes,
                  scope='Only event fields 6 and 18; no gameplay restoration for unfinished events')
    (cfg.reports / 'castle-entries.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print('Regular: 12 hundred-floor Castles, then 1 fifty-floor and 6 twenty-five-floor events')


if __name__ == '__main__':
    main()
