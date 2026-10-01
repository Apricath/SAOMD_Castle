"""Regenerate the complete enemy catalog exclusively from the pristine APK."""
import json
import zipfile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import text

def main():
    rows = []
    with zipfile.ZipFile(cfg.apk) as z:
        for name in sorted(n for n in z.namelist() if n.startswith('assets/en/data/enemies/enemy_') and n.endswith('.bin')):
            d = Data(z.read(name))
            for t in d.vector(d.root, 0):
                rows.append(dict(id=d.number(t, 0), name=text(d, t, 1), model=d.number(t, 3),
                                 thumbnail=text(d, t, 4), fields={str(k): v[0] for k, v in d.scalars(t).items()}, file=name))
    rows.sort(key=lambda r:r['id'])
    (cfg.analysis / 'enemy_catalog.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf8')
    print('Enemy catalog:', len(rows))

if __name__ == '__main__':
    main()
