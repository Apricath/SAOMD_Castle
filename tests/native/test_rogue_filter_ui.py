"""Slay's additional control must not alter the ordinary Filter resource tree."""
import struct,zlib
from zipfile import ZipFile
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tools.analysis.scout_assets import unpack
from tests.native.test_menu_resources import text,widget,walk
name='assets/en/ui/common/common_popup_sort_s.csb'
with ZipFile(cfg.apk) as z:old=Data(unpack(z.read(name)))
new=Data(zlib.decompress((cfg.resources/'patched_ui'/name).read_bytes()[16:]))
def records(d):
    return [(text(d,widget(d,n),0),text(d,n,0)) for n in walk(d,d.target(d.root,3))]
before=records(old);after=records(new)
assert [r for r in after if not r[0].startswith('slay_available_')]==before
buttons=[]
for n in walk(new,new.target(new.root,3)):
    w=widget(new,n)
    if text(new,w,0)=='slay_available_button':
        buttons.append(n);fs=new.fields(w)
        assert not new.number(w,4,byte=True),'Other modes must initially hide this control'
        assert struct.unpack_from('<2f',new.raw,fs[7])==(610,50)
        assert struct.unpack_from('<2f',new.raw,fs[11])==(210,84)
assert len(buttons)==2
print('PASS: native Filter tree retained, third control hidden by default on both pages')
