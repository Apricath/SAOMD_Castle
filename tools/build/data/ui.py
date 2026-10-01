"""Reassign Castle Settings / Difficulty using original Cocos Studio widgets."""
import sys,struct,zlib,zipfile
from pathlib import Path
from tools.build.config import cfg
HERE=cfg.resources
from tools.build.data.base_stages import ExactEditor,Data
from tools.build.data.ccz import decode_pvr
name='assets/en/ui/quest/quest_event_top_s.csb'
raw=zipfile.ZipFile(cfg.apk).read(name)
raw=zlib.decompress(decode_pvr(raw[12:])[4:]);d=Data(raw)
class CsbEditor(ExactEditor):
 def opaque(self,t,pointers,refs=None,changes=None,remove=()):
  refs=refs or {};changes=changes or {};fs=d.fields(t)
  vt=t-struct.unpack_from('<i',d.raw,t)[0];end=t+struct.unpack_from('<H',d.raw,vt+2)[0]
  positions=sorted(fs.values())+[end];b=self.builder
  b.StartObject(max([*fs,*refs,*changes])+1)
  for f,p in fs.items():
   if f in remove or f in refs or f in changes:continue
   if f in pointers:b.PrependUOffsetTRelativeSlot(f,self.old(d.target(t,f)),0)
   else:
    data=d.raw[p:positions[positions.index(p)+1]]
    b.Prep(min(4,len(data)),len(data));b.head-=len(data);b.Bytes[b.head:b.head+len(data)]=data;b.Slot(f)
  for f,data in changes.items():
   b.Prep(min(4,len(data)),len(data));b.head-=len(data);b.Bytes[b.head:b.head+len(data)]=data;b.Slot(f)
  for f,v in refs.items():b.PrependUOffsetTRelativeSlot(f,v,0)
  return b.EndObject()
ed=CsbEditor(d)
def txt(t,f):
 p=d.target(t,f);return d.raw[p+4:p+4+d.u32(p)].decode() if p else ''
def widget(n):
 p=d.target(n,2)
 while True:
  try:
   s=txt(p,0)
   if s and len(s)<100 and all(c.isprintable() for c in s):return p
  except:pass
  p=d.target(p,0)
def clone_widget(w,name,changes=None):
 return ed.opaque(w,(0,16,17,18,19,20),{0:ed.blob(name.encode())},dict({1:struct.pack('<I',0)},**{} )| (changes or {}),remove=(20,))
def clone_options(p,w,neww,button=False,label=False,text=b'Reset Castle'):
 if p==w:return neww
 child=d.target(p,0)
 newchild=clone_options(child,w,neww,button,label,text)
 refs={0:newchild}
 # A TextOptions row has fontSize at 3 and text at 4.
 if label and child==w:refs[4]=ed.blob(text)
 pointers=(0,1,2,4) if label and child==w else (0,1,2,3,4,5,6) if button and child==w else (0,)
 return ed.opaque(p,pointers,refs)
def copy_label(n,index,text=b'Reset Castle',prefix='castle_reset_label_'):
 w=widget(n);nw=clone_widget(w,prefix+str(index))
 opt=clone_options(d.target(n,2),w,nw,label=True,text=text)
 # CSLoader dereferences children()->size() even on leaf nodes. An absent
 # children vector is not equivalent to an explicitly empty vector here.
 return ed.opaque(n,(0,1,2,3),{1:ed.vector([]),2:opt})
def walk(n):
 name=txt(widget(n),0)
 if name in ('button_dungeon_detail','button_exchange_shop'):
  label,tag=(b'Settings',0x43535438) if name=='button_dungeon_detail' else (b'Difficulty',0x43534421)
  w=widget(n);nw=ed.opaque(w,(0,16,17,18,19,20),changes={6:struct.pack('<I',tag)})
  opt=clone_options(d.target(n,2),w,nw,button=True)
  labels=[]
  for i,c in enumerate(d.vector(n,1)):
   if txt(c,0)=='Text':
    labels.append(copy_label(c,i,label,'castle_entry_label_'))
   else:labels.append(ed.old(c))
  return ed.opaque(n,(0,1,2,3),{1:ed.vector(labels),2:opt}),True
 children=d.vector(n,1);replacements=[];changed=False
 for c in children:
  nc,diff=walk(c);replacements.append(nc);changed|=diff
 if not changed:return ed.old(n),False
 return ed.opaque(n,(0,1,2,3),{1:ed.vector(replacements)}),True
rootnode,changed=walk(d.target(d.root,3));assert changed
root=ed.opaque(d.root,(0,1,2,3,4,5),{3:rootnode});out=ed.finish(root)
p=HERE/'patched_ui'/name;p.parent.mkdir(parents=True,exist_ok=True)
p.write_bytes(struct.pack('>4sHHII',b'CCZ!',0,2,0,len(out))+zlib.compress(out,9))
assert zlib.decompress(p.read_bytes()[16:])==out
print('Castle Settings / Difficulty entries:',p)

# Independent content for the original ConfirmPopup. No server event models,
# original button callbacks, or action timeline are reused.
def find_named(n, name):
 if txt(widget(n),0)==name:return n
 for c in d.vector(n,1):
  found=find_named(c,name)
  if found:return found
 return None
# Combine pristine FlatBuffer graphs as aligned opaque tails. Relative offsets
# remain valid, so menu rows and the original ListView may share one editor.
def append_graph(path):
 global d
 r=zipfile.ZipFile(cfg.apk).read(path)
 raw=zlib.decompress(decode_pvr(r[12:])[4:]);offset=(len(d.raw)+15)&~15
 root=offset+struct.unpack_from('<I',raw)[0]
 d=Data(d.raw+b'\0'*(offset-len(d.raw))+raw)
 return root
list_donor=find_named(d.target(d.root,3),'quest_select')
row_root=append_graph('assets/en/ui/common/common_list_small_s.csb')
confirm_root=append_graph('assets/en/ui/confirm_popup/confirm_popup.csb')
source_button=find_named(d.target(row_root,3),'list_base')
source_label=find_named(d.target(row_root,3),'help_title')
source_image=find_named(d.target(row_root,3),'image_list')
confirm_label=find_named(d.target(confirm_root,3),'text_body')
def menu_label(n,name,value,position,size,color=None):
 w=widget(n)
 changes={7:struct.pack('<2f',*position),11:struct.pack('<2f',*size),4:b'\1'}
 if color:changes[10]=color
 nw=clone_widget(w,name,changes)
 def options(p):
  if p==w:return nw
  child=d.target(p,0);refs={0:options(child)}
  if child==w:
   refs[4]=ed.blob(value.encode())
   return ed.opaque(p,(0,1,2,4),refs,changes={3:struct.pack('<I',30)})
  return ed.opaque(p,(0,),refs)
 return ed.opaque(n,(0,1,2,3),{1:ed.vector([]),2:options(d.target(n,2))})
def content_file(menu):
 global ed
 ed=CsbEditor(d);children=[]
 if menu:
  items=[]
  for i in range(7):
   w=widget(source_button)
   nw=clone_widget(w,'castle_menu_button_'+str(i),{6:struct.pack('<I',0x43534d10+i),7:struct.pack('<2f',0,0),4:b'\1',15:b'\1'})
   opt=clone_options(d.target(source_button,2),w,nw,button=True)
   labels=[ed.old(source_image),menu_label(source_label,'castle_menu_label_%d_0'%i,'Settings',(343,100),(650,70))]
   items.append(ed.opaque(source_button,(0,1,2,3),{1:ed.vector(labels),2:opt}))
  w=widget(list_donor)
  nw=clone_widget(w,'castle_menu_list',{7:struct.pack('<2f',10,0),9:struct.pack('<2f',0,0),11:struct.pack('<2f',730,850),4:b'\1',15:b'\1'})
  def list_options(p):
   if p==w:return nw
   child=d.target(p,0)
   # ListViewOptions: widget/resource plus callback strings at 16..18.
   # Other slots are scalars/inline vectors/colors, not relative pointers.
   return ed.opaque(p,(0,1,16,17,18) if child==w else (0,),{0:list_options(child)})
  children=[ed.opaque(list_donor,(0,1,2,3),{1:ed.vector(items),2:list_options(d.target(list_donor,2))})]
 else:
  children=[menu_label(confirm_label,'castle_menu_message','Confirm operation',(375,0),(730,250))]
 rn=d.target(d.root,3);w=widget(rn)
 nw=clone_widget(w,'castle_menu_content',{7:struct.pack('<2f',0,0),9:struct.pack('<2f',0,0),11:struct.pack('<2f',750,850 if menu else 250)})
 rn=ed.opaque(rn,(0,1,2,3),{1:ed.vector(children),2:clone_options(d.target(rn,2),w,nw)})
 root=ed.opaque(d.root,(0,1,2,3,4,5),{3:rn});out=ed.finish(root)
 path=HERE/'patched_ui/assets/en/ui/quest'/('castle_local_settings.csb' if menu else 'castle_local_confirm.csb')
 path.write_bytes(struct.pack('>4sHHII',b'CCZ!',0,2,0,len(out))+zlib.compress(out,9))
 print('Local dialog content:',path)
content_file(True)
content_file(False)
