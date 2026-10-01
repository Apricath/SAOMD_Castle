"""Restore the original three Scout still groups and enlarge only the cover asset."""
import hashlib
import io
import json
import struct
from collections import Counter
from zipfile import ZipFile
from PIL import Image
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import text
from tools.analysis.scout_assets import unpack

COVER_SIZE = (680, 847)

def still_size(z):
    prefix = 'assets/en/ss/others/character_lottery_s/'
    animation = unpack(z.read(prefix + 'character_lottery.ssbp'))
    assert animation[:4] == b'SSPB'
    for i in range(1, 8):
        with Image.open(io.BytesIO(unpack(z.read(prefix + f'still_{i}.png')))) as im:
            assert im.size == (256, 144)
        name = animation.index(f'still_{i}\0'.encode())
        map_at = animation.index(struct.pack('<I', name))
        cell_ref = animation.index(struct.pack('<I', map_at))
        # Cell: name pointer, map pointer, index, x, y, width, height.
        assert struct.unpack_from('<5H', animation, cell_ref + 4) == (0, 0, 0, 256, 144)
    return (256, 144)

def still_paths(z):
    d = Data(z.read('assets/en/data/asset_hash.bin'))
    return sorted(text(d, t, 0) for t in d.vector(d.root, 0)
                  if text(d, t, 0).startswith('images/lottery/still/'))

def main():
    out = cfg.resources / 'patched_ui/assets/en'
    rows = []
    with ZipFile(cfg.apk) as z:
        size = still_size(z)
        paths = still_paths(z)
        assert Counter(p.split('/')[3] for p in paths) == {'1': 9, '2': 13, '3': 14}
        for path in paths:
            source = 'assets/en/images/story/still/' + path.rsplit('/', 1)[1]
            raw = z.read(source)
            assert raw[:2] == b'\xff\xd8', source
            target = out / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(io.BytesIO(raw)) as im:
                source_size = im.size
                # Resize the whole frame, never crop to the animated cell rect.
                im.convert('RGB').resize(size, Image.Resampling.LANCZOS).save(target, quality=95, subsampling=0)
            rows.append(dict(group=int(path.split('/')[3]), path=path, source=source,
                             source_size=source_size, texture_size=size,
                             source_sha256=hashlib.sha256(raw).hexdigest(),
                             sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
    header = ['// Original asset_hash.bin groups; never all story illustrations.',
              'static const struct {unsigned group;const char*path;} scout_stills[]={']
    header += ['{%d,%s},' % (r['group'], json.dumps(r['path'])) for r in rows]
    header += ['};']
    (cfg.generated / 'scout_stills.h').write_text('\n'.join(header)+'\n', encoding='utf8')
    cover = out / 'images/lottery/999/29991_scout_top_s.png'
    with Image.open(cfg.values['scout_banner']) as im:
        source_size = im.size
        im.convert('RGB').resize(COVER_SIZE, Image.Resampling.LANCZOS).save(cover)
    report = dict(stills=rows, still_cell_size=size, source_cover_size=source_size, cover_size=COVER_SIZE,
                  cover_sha256=hashlib.sha256(cover.read_bytes()).hexdigest(),
                  native_cover_transform='unchanged; 0.9 scale in 750-wide UI')
    (cfg.reports / 'scout-visuals.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    print('Scout visuals: original 9/13/14 still groups; cover 680x847; UI layout unchanged.')

if __name__ == '__main__':
    main()
