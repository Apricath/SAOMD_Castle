"""Generate the one offline OS pool from pristine character master data."""
import hashlib,json,shutil
from pathlib import Path
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import text

OS_IDS=(14015,64012,84022,104018,124009)
RATES={2:75,3:21,4:4}
REPLACEMENTS={2:1,3:2,4:50}

def roster(z):
    d=Data(z.read('assets/en/data/character.bin'));names=set(z.namelist());rows=[]
    for t in d.vector(d.root,0):
        ident,rarity=d.number(t,0),d.number(t,1,byte=True)
        if rarity not in (2,3) and ident not in OS_IDS:continue
        model=text(d,t,17)
        required=[f'assets/en/images/unit/thumbnail/{s}/thumbnail_{ident}.png' for s in (128,256)]
        required+=[f'assets/en/images/character/character_{ident}.png']
        assert all(p in names for p in required),(ident,required)
        assert any('/ss/unit/' in p and model in p for p in names),model
        rows.append(dict(id=ident,rarity=rarity,name=text(d,t,2),model=model))
    rows.sort(key=lambda r:r['id'])
    assert len(rows)==59 and {r['id'] for r in rows if r['rarity']==4}==set(OS_IDS)
    assert [sum(r['rarity']==s for r in rows) for s in (2,3,4)]==[22,32,5]
    return rows

def main():
    with ZipFile(cfg.apk) as z:rows=roster(z)
    banner=Path(cfg.values['scout_banner'])
    assert banner.is_file(),'Set scout_banner to the user-provided OS cover; do not synthesize it.'
    out=cfg.resources/'patched_ui/assets/en/images/lottery';out.mkdir(parents=True,exist_ok=True)
    out=out/'999';out.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(banner,out/'29991_scout_top_s.png')
    cfg.generated.mkdir(parents=True,exist_ok=True);cfg.reports.mkdir(parents=True,exist_ok=True)
    header=['// Generated from original master data. No other four-star entries.',
            'static const ScoutCard scout_cards[SCOUT_COUNT]={']
    header += ['{%d,%d},'%(r['id'],r['rarity']) for r in rows]
    header+=['};']
    (cfg.generated/'scout_catalog.h').write_text('\n'.join(header)+'\n',encoding='utf8')
    rules=['// Generated probability and duplicate rules: one source for display and draw.']
    rules += ['#define SCOUT_RATE_%d %du'%(k,v) for k,v in RATES.items()]
    rules += ['#define SCOUT_REPLACE_%d %du'%(k,v) for k,v in REPLACEMENTS.items()]
    description=('Offline Scout: FREE. 4-star %d%% (OS five only, %.1f%% each); '
                 '3-star %d%%; 2-star %d%%. No steps or guarantees. '
                 'Duplicates: Holy Hacking Crystals, %d / %d / %d.' %
                 (RATES[4],RATES[4]/5,RATES[3],RATES[2],REPLACEMENTS[2],REPLACEMENTS[3],REPLACEMENTS[4]))
    rules += ['#define SCOUT_DESCRIPTION '+json.dumps(description)]
    (cfg.generated/'scout_rates.h').write_text('\n'.join(rules)+'\n',encoding='utf8')
    report=dict(pool_id=29991,characters=rows,rates=RATES,
                draw_counts=[1,11],price=0,pity=False,steps=False,
                duplicate_rule={'item_id':2003,'amount_by_rarity':REPLACEMENTS,'origin':'explicit offline rule'},
                cover_sha256=hashlib.sha256(banner.read_bytes()).hexdigest())
    (cfg.reports/'scout-catalog.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('Scout: 5 OS four-star + 32 three-star + 22 two-star; rates 4/21/75.')

if __name__=='__main__':main()
