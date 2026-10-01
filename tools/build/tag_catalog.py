"""Generate names and native Filter identities; never infer Ability from prose."""
import hashlib
import json
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.build.data.crypto import text

# ARM32 SortPopupUI -> 0x889770 switch, checked against its TBB targets.
ABILITY_TEXT = (100535,100528,100529,100530,100525,100532,100533,100534,
                100531,100526,100527,100517,100521,100522,100520,100518,
                100519,100523,100524,100536)

def main():
    with ZipFile(cfg.apk) as z:
        raw=z.read('assets/en/data/character_type.bin')
        strings=z.read('assets/en/data/localization_info.bin')
    d=Data(raw);rows=d.vector(d.root,0)
    people=[(d.number(t,0),text(d,t,1),d.number(t,2,byte=True)) for t in rows]
    visible=[(k,n) for k,n,show in people if show==1]
    assert len(visible)==28 and all(show in (0,1) for _,_,show in people)
    names=visible+[(0,'Other')]
    indices={k:i for i,(k,_) in enumerate(visible)}
    d=Data(strings);labels={d.number(t,0):text(d,t,1) for t in d.vector(d.root,0)}
    abilities=[' '.join(labels[k].split()) for k in ABILITY_TEXT]
    quote=lambda x:json.dumps(x,ensure_ascii=True)
    out=['// Generated from pristine native Filter tables. Revision 1.',
         '#define CASTLE_PERSON_COUNT 29', '#define CASTLE_ABILITY_COUNT 20',
         'static const char *const castle_person_names[]={'+','.join(quote(n) for _,n in names)+'};',
         'static const char *const castle_ability_names[]={"",'+','.join(map(quote,abilities))+'};',
         'typedef struct {unsigned id,index;} CastlePersonCategory;',
         'static const CastlePersonCategory castle_person_categories[]={']
    out.extend('{%u,%u},'%(k,indices[k] if show else 28) for k,_,show in people)
    out.append('};')
    cfg.generated.mkdir(parents=True,exist_ok=True)
    (cfg.generated/'tag_catalog.h').write_text('\n'.join(out)+'\n',encoding='utf8')
    cfg.reports.mkdir(parents=True,exist_ok=True)
    (cfg.reports/'tag-catalog.json').write_text(json.dumps(dict(
        revision=1,character_type_sha256=hashlib.sha256(raw).hexdigest(),
        localization_sha256=hashlib.sha256(strings).hexdigest(),
        native_person_field=53,native_other_flag=0,
        native_ability_vector={'arm32':'0x4b0','arm64':'0x7d0'},
        people=names,abilities=list(enumerate(abilities,1))),ensure_ascii=False,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
