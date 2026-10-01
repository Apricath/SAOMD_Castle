"""Read generated CSB graphs: regressions observed in the R20 device preview."""
import struct,zlib
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data

def text(d,t,f):
 p=d.target(t,f)
 return d.raw[p+4:p+4+d.u32(p)].decode() if p else ''
def widget(d,n):
 p=d.target(n,2)
 for _ in range(8):
  try:
   s=text(d,p,0)
   if s and len(s)<100 and s.isprintable():return p
  except (ValueError,UnicodeError,struct.error):pass
  p=d.target(p,0)
 raise AssertionError('Missing WidgetOptions')
def walk(d,n):
 yield n
 for c in d.vector(n,1):yield from walk(d,c)
for kind in ('settings','confirm'):
 p=cfg.resources/'patched_ui/assets/en/ui/quest'/('castle_local_'+kind+'.csb')
 d=Data(zlib.decompress(p.read_bytes()[16:]));root=d.target(d.root,3)
 nodes={text(d,widget(d,n),0):n for n in walk(d,root)}
 w=widget(d,root)
 assert struct.unpack_from('<2f',d.raw,d.fields(w)[11])[0]==750
 labels=[n for n in nodes if n.startswith('castle_menu_label_') or n=='castle_menu_message']
 assert len(labels)==(7 if kind=='settings' else 1)
 for name in labels:
  n=nodes[name];w=widget(d,n)
  assert d.number(w,4,1,byte=True)==1,(name,'text hidden')
  opt=d.target(n,2)
  while d.target(opt,0)!=w:opt=d.target(opt,0)
  assert text(d,opt,4) in ('Settings','Confirm operation')
 if kind=='settings':
  n=nodes['castle_menu_list'];assert text(d,n,0)=='ListView'
  children=d.vector(n,1);assert len(children)==7
  tags=[d.number(widget(d,c),6) for c in children]
  assert tags==list(range(0x43534d10,0x43534d17))
  for c in children:
   w=widget(d,c)
   assert struct.unpack_from('<2f',d.raw,d.fields(w)[11])==(686,200)
print('PASS: visible labels, 750-wide dialogs, native ListView and seven original large rows')
p=cfg.resources/'patched_ui/assets/en/ui/quest/quest_event_top_s.csb'
d=Data(zlib.decompress(p.read_bytes()[16:]));nodes=list(walk(d,d.target(d.root,3)))
assert not any(text(d,widget(d,n),0)=='button_castle_reset_all' for n in nodes)
for name,tag,label in [('button_dungeon_detail',0x43535438,'Settings'),('button_exchange_shop',0x43534421,'Difficulty')]:
 entries=[n for n in nodes if text(d,widget(d,n),0)==name];assert len(entries)==1
 assert d.number(widget(d,entries[0]),6)==tag
 labels=[n for n in d.vector(entries[0],1) if text(d,n,0)=='Text'];assert labels
 for n in labels:
  w=widget(d,n);opt=d.target(n,2)
  while d.target(opt,0)!=w:opt=d.target(opt,0)
  assert text(d,opt,4)==label
print('PASS: homepage Settings / Difficulty, no separate reset widget')
