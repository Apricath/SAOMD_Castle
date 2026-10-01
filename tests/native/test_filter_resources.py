"""Read generated selectors: skin references, touch isolation and layout bounds."""
import struct,zlib
from tools.build.config import cfg
from tools.build.data.flatbuffer_tools import Data
from tests.native.test_menu_resources import text,widget,walk
for kind,count,cols in [('people',29,3),('weapons',11,3),('attributes',7,3),('rarity',6,3),('ability',20,3)]:
 p=cfg.resources/'patched_ui/assets/en/ui/quest'/('castle_filter_'+kind+'.csb')
 d=Data(zlib.decompress(p.read_bytes()[16:]));root=d.target(d.root,3)
 entries=list(walk(d,root));names=[text(d,widget(d,n),0) for n in entries]
 assert len(names)==len(set(names)),'ambiguous widget lookup'
 nodes=dict(zip(names,entries));listing=nodes['castle_filter_list']
 assert text(d,listing,0)=='ListView' and len(d.vector(listing,1))==(count+cols-1)//cols
 # Check dimensions actually consumed by ButtonReader, not only design size.
 # fix3 passed the latter while rendering an inherited 210x84 button under a
 # caption positioned for 340x120. Cover controls and selected overlays too.
 for n in entries:
  w=widget(d,n);p=d.target(n,2)
  while d.target(p,0)!=w:p=d.target(p,0)
  if text(d,n,0)=='Button':
   assert d.number(p,11,0,byte=True)==1
   assert struct.unpack_from('<2f',d.raw,d.fields(p)[10])==struct.unpack_from('<2f',d.raw,d.fields(w)[11])
  if text(d,n,0)=='Text':
   assert d.number(p,7)==d.number(p,8)==1,'text must center within its area'
   assert d.number(p,10,0,byte=True)==1
 if kind=='ability':
  rows=d.vector(listing,1)
  total=sum(struct.unpack_from('<2f',d.raw,d.fields(widget(d,n))[11])[1] for n in rows)
  assert total<=struct.unpack_from('<2f',d.raw,d.fields(widget(d,listing))[11])[1], '20 abilities must fit without scrolling'
 for i in range(count):
  n=nodes['castle_filter_button_'+str(i)];w=widget(d,n)
  assert d.number(w,6)==0x43534e00+i and d.number(w,15,0,byte=True)==1
  x,y=struct.unpack_from('<2f',d.raw,d.fields(w)[7]);width,height=struct.unpack_from('<2f',d.raw,d.fields(w)[11])
  assert 0<=x and x+width<=728 and y>=0
  n=nodes['castle_filter_selected_'+str(i)];w=widget(d,n)
  assert d.number(w,15,0,byte=True)==0 and d.number(w,6)==0
  p=d.target(n,2)
  while d.target(p,0)!=w:p=d.target(p,0)
  assert text(d,d.target(p,1),0).endswith('button_generic_m_2.png')
  n=nodes['castle_filter_label_'+str(i)];w=widget(d,n);p=d.target(n,2)
  assert struct.unpack_from('<2f',d.raw,d.fields(w)[7])==(width/2,height/2),'caption not centered'
  assert struct.unpack_from('<2f',d.raw,d.fields(w)[9])==(.5,.5)
  while d.target(p,0)!=w:p=d.target(p,0)
  label=text(d,p,4)
  assert label and len(label.splitlines())<=2,(kind,label)
 assert not any(n.startswith('castle_filter_mark_') for n in nodes),'footer must not displace centered captions'
 assert not any('tab_sort' in n or 'page_2' in n for n in nodes)
print('PASS: five Filter categories, centered captions, native skins, non-interactive selection overlays and bounded grids')
