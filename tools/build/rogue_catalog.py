"""Build Slay's playable master identities without merging evolution forms."""
import json
from collections import Counter
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import text

def main():
    with ZipFile(cfg.apk) as z:
        d=Data(z.read('assets/en/data/character.bin'));names=set(z.namelist());rows=[]
        excluded=[]
        for t in d.vector(d.root,0):
            ident,rarity,element,job=[d.number(t,f,byte=f!=0) for f in (0,1,9,3)]
            model=text(d,t,17)
            playable=(1<=rarity<=6 and 1<=element<=7 and 1<=job<=11 and model
                and f'assets/en/images/unit/thumbnail/128/thumbnail_{ident}.png' in names
                and f'assets/en/images/character/character_{ident}.png' in names
                and any('/ss/unit/' in p and model in p for p in names))
            if not playable:excluded.append(ident);continue
            rows.append(dict(id=ident,rarity=rarity,element=element,name=text(d,t,2),model=model))
    rows.sort(key=lambda r:r['id'])
    assert len(rows)<=2048 and len({r['id'] for r in rows})==len(rows)
    counts=Counter(r['rarity'] for r in rows)
    assert counts[4]>=67 and counts[5]>=75 and counts[6]>=57,counts
    assert {r['element'] for r in rows if r['rarity']==4}==set(range(1,8))
    cfg.generated.mkdir(parents=True,exist_ok=True);cfg.reports.mkdir(parents=True,exist_ok=True)
    code='// Generated from playable master identities; distinct evolutions stay distinct.\n'
    code+='static const SlayCard slay_catalog[]={\n'+''.join('{%d,%d,%d},\n'%(r['id'],r['rarity'],r['element']) for r in rows)+'};\n'
    code+='static const char *const slay_names[]={\n'+''.join(json.dumps(r['name'])+',\n' for r in rows)+'};\n'
    (cfg.generated/'rogue_catalog.h').write_text(code,encoding='utf8')
    (cfg.reports/'rogue-catalog.json').write_text(json.dumps(dict(counts=counts,characters=rows,excluded=excluded),ensure_ascii=False,indent=2),encoding='utf8')
    print(dict(counts=counts,excluded=len(excluded)))

if __name__=='__main__':main()
