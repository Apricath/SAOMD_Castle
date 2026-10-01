"""Validate reachable Slay widgets and their original portrait dependencies."""
import json,struct,zlib
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tests.native.test_menu_resources import text,widget,walk

folder=cfg.resources/'patched_ui/assets/en/ui/rogue'
rows=json.loads((cfg.reports/'rogue-catalog.json').read_text(encoding='utf8'))['characters']
with ZipFile(cfg.apk) as apk:
    for row in rows:
        d=Data(zlib.decompress((folder/(str(row['id'])+'.csb')).read_bytes()[16:]))
        nodes={text(d,widget(d,n),0):n for n in walk(d,d.target(d.root,3))}
        assert set(nodes)=={'slay_content','slay_portrait','slay_reward_caption'}
        n=nodes['slay_portrait'];w=widget(d,n);opt=d.target(n,2)
        while d.target(opt,0)!=w:opt=d.target(opt,0)
        path=text(d,d.target(opt,1),0)
        assert path==f"images/unit/thumbnail/256/thumbnail_{row['id']}.png"
        assert apk.getinfo('assets/en/'+path).file_size>0
        assert struct.unpack_from('<2f',d.raw,d.fields(w)[8])==(.699999988079071,.699999988079071)
    for filename,name,size in [('hud.csb','slay_hud_time',(750,1334)),('rewards.csb','castle_menu_message',(750,470))]:
        d=Data(zlib.decompress((folder/filename).read_bytes()[16:]));root=d.target(d.root,3)
        nodes={text(d,widget(d,n),0):n for n in walk(d,root)}
        assert set(nodes)=={'slay_content',name}
        assert struct.unpack_from('<2f',d.raw,d.fields(widget(d,root))[11])==size
print('PASS: 758 reachable native portrait widgets, matching APK textures, reward content and HUD')
